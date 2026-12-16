#!/bin/bash
# Draft-only isolation experiment. No repository credentials enter any container.
set -euo pipefail
root=$(mktemp -d "$RUNNER_TEMP/orjson-probe.XXXXXXXX")
mkdir "$root"/{inputs,fixture,empty,origin,packages,probe,source}
touch "$root/blank"
git archive HEAD | tar -x -C "$root/source"
cp .github/orjson-probe/* scripts/check_ci_security.py "$root/probe/"
case "$1" in
    minimum) cp requirements_test_min.txt "$root/inputs/fixture.txt" ;;
    current)
        cp requirements_test.txt "$root/inputs/fixture.txt"
        cp requirements_typing.txt "$root/inputs/typing.txt"
        ;;
    *) exit 2 ;;
esac
cp requirements_ci_security.txt "$root/inputs/constraints.txt"
# Hash-pin the bootstrap and build wheels needed by the two sdists.
cat > "$root/inputs/build.txt" <<'BUILD'
pip==26.3.1 --hash=sha256:5a08f47025d7d2502ca1434017098ba9ad26ab253cbfde8065aa4accc0d22afb
setuptools==84.2.1 --hash=sha256:ca140b45d5325a9478f880e351484f62fef15f336462e449ca0c03c873d589c2
wheel==0.48.0 --hash=sha256:3217dcc807155e45db462d7ef2431f5ddda0d7273b700d05a67b271ceb1287ab
poetry-core==2.5.0 --hash=sha256:98ee465b66f7e14bb9fbe68fb5e00d0cff184f036993ec94610ae4b5612f3add
cython==3.3.2 --hash=sha256:0b2b865e94b0464bc3e1b4aeee4b9224b19727e26ba2b53c535eb6c9729c1822
BUILD

image='python:3.14.11-trixie@sha256:40c1ebb9cd00eeb3d5d741f460f7dadeda104d878ea6ee80d3168273e37096f5'
docker pull "$image"
private="rw,exec,nosuid,nodev,mode=0700,uid=$(id -u),gid=$(id -g)"
common=(docker run --rm --pull=never --read-only --user "$(id -u):$(id -g)"
    --cap-drop=ALL --security-opt=no-new-privileges:true --pids-limit=512
    --tmpfs "/tmp:$private,size=3g"
    -e HOME=/tmp -e PIP_DISABLE_PIP_VERSION_CHECK=1 -e PIP_NO_CACHE_DIR=1
    -e PYTHONDONTWRITEBYTECODE=1 -v "$root/probe:/probe:ro")
offline=("${common[@]}" --network=none -e UV_OFFLINE=true -e PIP_NO_INDEX=1)

echo "Acquire hash-locked inputs without running source builds"
"${common[@]}" -v "$root/inputs:/inputs:ro" -v "$root/packages:/packages" \
    -v "$root/origin:/origin" "$image" python -I /probe/fetch.py /packages /origin /inputs

echo "Build the fixture offline without the original wheel"
"${offline[@]}" -v "$root/inputs:/inputs:ro" -v "$root/packages:/packages:ro" \
    -v "$root/fixture:/fixture" "$image" bash /probe/build.sh

echo "Install only the original wheel using a clean offline interpreter"
"${offline[@]}" -v "$root/origin:/origin:ro" -v "$root/fixture:/fixture" \
    "$image" bash /probe/original.sh

site=/fixture/lib/python3.14/site-packages
testbox=("${offline[@]}" -v "$root/fixture:/fixture:ro"
    --tmpfs "/work:$private,size=1g")
mask=(-v "$root/empty:$site/orjson:ro")
preflight=("$image" /fixture/bin/python -I -S /probe/check.py preflight)

# Never start site initialization in these controls. A Docker error is not a rejection.
reject() {
    local reason=$1 output status
    shift
    status=0
    output=$("${testbox[@]}" "$@" "${preflight[@]}" 2>&1) || status=$?
    if [[ $status != 1 ]] || ! grep -Fxq "BLOCK: $reason" <<<"$output"; then
        printf 'Unexpected result for %s (%s)\n%s\n' "$reason" "$status" "$output" >&2
        exit 1
    fi
    printf 'Negative control passed: %s\n' "$reason"
}

reject "original visible"
reject "metadata missing" "${mask[@]}" -v "$root/empty:$site/orjson-3.13.0.dist-info:ro"
reject "hook" "${mask[@]}" -v "$root/blank:$site/meteorjson_orjson_startup.pth:ro"
reject "staging or cache" "${mask[@]}" -v "$root/empty:/packages:ro"
reject "native copy" "${mask[@]}" -v "$root$site/orjson/orjson.cpython-314-x86_64-linux-gnu.so:/tmp/copy.dat:ro"

echo "Run the full suite offline. This result is not a release decision."
"${testbox[@]}" "${mask[@]}" -v "$root/source:/source:ro" \
    "$image" bash /probe/suite.sh "$1"
