#!/usr/bin/env bash
# Build the Labra image with any of the supported builders, so a move away from Docker is a
# change of command, not of Dockerfile (ADR-0009).
#
#   scripts/build_image.sh --builder docker|podman|buildah|kaniko [--tag REF] [--platform P]
#                          [--backup]
#
# --backup builds the one-shot backup image from deploy/backup (ADR-0013) instead of the app.
# Kaniko runs as a container on whichever engine is present (docker or podman) and the result
# is loaded into that engine. Exit 0 built, 1 failed, 2 unchecked (builder not installed).
set -uo pipefail

ROOT=$(cd "$(dirname "$0")/.." && pwd)
# The maintained fork; the original Google project was archived in 2025.
KANIKO_IMAGE=ghcr.io/osscontainertools/kaniko:v1.28.5@sha256:738807f0e31daf07743f89260a95956dcc6ee4f62553f4f6344c990cabab8675

builder=docker
tag=
platform=
ctx=$ROOT
while (($#)); do
  case $1 in
    --builder) builder=$2; shift 2 ;;
    --tag) tag=$2; shift 2 ;;
    --platform) platform=$2; shift 2 ;;
    --backup) ctx=$ROOT/deploy/backup; shift ;;
    -h | --help) sed -n '2,12p' "$0"; exit 0 ;;
    *) echo "unknown argument: $1" >&2; exit 1 ;;
  esac
done
if [[ -z $tag ]]; then
  [[ $ctx == "$ROOT" ]] && tag=localhost/labra:dev || tag=localhost/labra-backup:dev
fi

need() {
  if ! command -v "$1" >/dev/null 2>&1; then
    echo "UNCHECKED: $1 is not installed." >&2
    exit 2
  fi
}

engine() {
  for e in docker podman; do
    if command -v "$e" >/dev/null 2>&1 && "$e" info >/dev/null 2>&1; then
      echo "$e"
      return
    fi
  done
}

# The images the Dockerfile builds FROM, leaving out its own stages.
base_images() {
  awk 'toupper($1) == "FROM" {
         image = ""
         for (i = 2; i <= NF; i++) if ($i !~ /^--/) { image = $i; break }
         if (!(image in stage)) print image
         if (toupper($(NF - 1)) == "AS") stage[$NF] = 1
       }' "$ctx/Dockerfile" | sort -u
}

# A registry may answer "not found" or drop the connection once though the next pull works
# (ghcr.io did for the pinned uv image on 2026-12-15). Docker pulls a base image once per build,
# so the docker builder pulls them first, up to PULL_TRIES times each (default 3).
pull_base_images() {
  local image try tries=${PULL_TRIES:-3}
  for image in $(base_images); do
    for ((try = 1; ; try++)); do
      docker pull -q ${platform:+--platform "$platform"} "$image" >/dev/null && break
      if ((try >= tries)); then
        echo "could not pull $image after $tries tries" >&2
        return 1
      fi
      echo "pull of $image failed (try $try of $tries); trying again" >&2
      sleep "${PULL_WAIT:-$((try * 5))}"
    done
  done
}

case $builder in
  docker)
    need docker
    pull_base_images || exit 1
    if [[ -n $platform ]]; then
      docker buildx build --platform "$platform" -t "$tag" "$ctx"
    else
      docker build -t "$tag" "$ctx"
    fi
    ;;
  podman | buildah)
    need "$builder"
    # --format docker keeps the HEALTHCHECK; the OCI format has no field for it.
    "$builder" build --format docker ${platform:+--platform "$platform"} -t "$tag" "$ctx"
    ;;
  kaniko)
    rt=$(engine)
    if [[ -z $rt ]]; then
      echo "UNCHECKED: kaniko needs docker or podman to run in." >&2
      exit 2
    fi
    name=labra-kaniko-$$
    trap '"$rt" rm -f "$name" >/dev/null 2>&1' EXIT
    # Kaniko pulls the base images itself, past the engine's cache; it tries a pull only once
    # unless told, and Docker Desktop's proxy drops a registry connection now and then.
    "$rt" run --name "$name" -v "$ctx:/workspace:ro" "$KANIKO_IMAGE" \
      --context dir:///workspace --dockerfile Dockerfile --image-download-retry 3 \
      ${platform:+--custom-platform "$platform"} \
      --no-push --destination "$tag" --tar-path /tmp/labra.tar || exit 1
    # `cp -` wraps the file in a tar stream; unwrap it before loading.
    "$rt" cp "$name:/tmp/labra.tar" - | tar -xO | "$rt" load || exit 1
    ;;
  *)
    echo "unknown builder: $builder" >&2
    exit 1
    ;;
esac
