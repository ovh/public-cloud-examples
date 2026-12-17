# 04 — OPNsense Cloud-Ready image

> **⚠️ Unofficial image — user responsibility**
>
> The image referenced by default in `config.tf` (`OPNsense-<opnsense_version>-cloudready.qcow2`, `26.7` at the time this guide was written) is a **community image, neither produced nor validated by the OPNsense project**. It is hosted on an OVHcloud S3 bucket for convenience. **Its use is entirely at your own risk.** No guarantee of availability or updates is provided; a `.sha256` file is published next to each newly built image (see [Verifying a downloaded image](#verifying-a-downloaded-image)). Rebuilding this image yourself from the official OPNsense sources is strongly recommended, following the procedure below.

---

## Why this image exists

OPNsense does not publish a cloud-ready image compatible with OpenStack. The closest official image (`nano-amd64`) is designed for bare-metal or classic VM environments: it does not read the **OpenStack config-drive** (`/dev/iso9660/config-2`) and therefore cannot inject a configuration at first boot through `user_data`.

To integrate OPNsense into an OVHcloud Public Cloud (OpenStack) environment, a bootstrap mechanism must be added that:

1. mounts the OpenStack config-drive at boot,
2. copies the `user_data` file (an OPNsense `config.xml`) to `/conf/config.xml`,
3. forces a reboot so that OPNsense loads the configuration cleanly.

---

## What the image contains

| Component | Detail |
|-----------|--------|
| **Base** | Official OPNsense nano-amd64 image (downloaded from `pkg.opnsense.org`) |
| **Addition** | `08-custom-bootstrap` script injected into `/usr/local/etc/rc.syshook.d/early/` |
| **Format** | Compressed qcow2 (`qemu-img convert -c`) |
| **Storage** | Public OVHcloud S3 bucket (`eu-west-par`) |

The image contains no pre-filled OPNsense configuration: it starts in a clean state and waits for a configuration through the config-drive.

---

## How the bootstrap works at first boot

The `08-custom-bootstrap` script runs in the `early` phase of `rc.syshook` (before the OPNsense services start). The decision is taken **once, at first boot**:

1. **Idempotent guard** — if `/root/.bootstrap_done` exists, the script does nothing (the configuration is never overwritten on later reboots).
2. **Production guard** — if `/conf/config.xml` is no longer the factory configuration (`/usr/local/etc/config.xml`), the system is already configured: the bootstrap is skipped, even if the flag was removed. At first boot OPNsense has just copied the factory configuration to `/conf/config.xml` (`import` phase, before `early`) and nothing can have changed it yet.
3. **Config-drive wait** — waits up to 10 seconds for `/dev/iso9660/config-2`. Without a config-drive, the system boots normally (the flag is not set, so a later boot can still inject as long as the configuration is still the factory one).
4. **Validation** — if there is no `user_data`, or if it is not an OPNsense `config.xml` (no `<opnsense>` element, e.g. a cloud-init YAML passed by mistake), it is ignored and the system boots normally on its factory configuration.
5. **Injection** — the factory configuration is kept as `/conf/config.xml.pre-bootstrap`, `openstack/latest/user_data` is copied to `/conf/config.xml`, the `/root/.bootstrap_done` flag is dropped, then the system **reboots**.

The reboot is intentional: it ensures the OPNsense kernel and every network interface load the new configuration from a clean state.

---

## Rebuilding the image yourself

### Prerequisites

- A FreeBSD instance (OVHcloud Public Cloud or other) with:
  - `bash` and `qemu-img` (`bash` and `qemu-tools` or `qemu` packages)
  - `aws` CLI configured with the credentials of your OVHcloud S3 bucket
  - `openssl`, `fetch`, `lockf`, `mdconfig` and `sha256` come with the FreeBSD base system
- An OVHcloud S3 bucket with public read access (or private if you adapt `config.tf`)

### What the build script checks

- **Version and series** — OPNsense stores images by series (`releases/26.7/`) but a series folder can hold a minor release (`releases/26.1/OPNsense-26.1.6-nano-amd64.img.bz2`). The script takes the image version (`26.7`, `26.7.3`, `27.1`) and derives the series from it.
- **Signing key** — the OPNsense signing key (`OPNsense-<series>.pub`) is downloaded from `pkg.opnsense.org` **and** from an independent mirror (`mirrors.dotsrc.org`); the build stops if they differ.
- **Signature and checksum** — the signature of the checksums file is verified with that key, then the SHA-256 of the nano image is checked against it.
- **One build at a time** — the script locks `/var/run/opnsense-build.lock`; a second run exits immediately with code `75`.
- **Clean failure** — whatever step fails (or if the build is interrupted), the image is unmounted, the memory disk detached and the work directory removed. Errors are printed as `ERROR: …` on stderr.
- **Published checksum** — `OPNsense-<version>-cloudready.qcow2.sha256` is uploaded right after the image (see [Verifying a downloaded image](#verifying-a-downloaded-image)).

Run it with `DRY_RUN=1` to build and verify everything without uploading: `DRY_RUN=1 ./build-cloud-img.sh 26.7`.

### Build script — `build-cloud-img.sh`

```bash
#!/usr/local/bin/bash
# ================================================
# OPNsense -> qcow2 Cloud-Ready (FreeBSD runner)
# Usage: ./build-cloud-img.sh <version>   ex: 26.7, 26.7.3, 27.1
#   DRY_RUN=1  -> build and verify everything, but do not upload to S3
# ================================================

set -euo pipefail

VERSION="${1:?Usage: $0 <version>  (ex: 26.7 or 26.7.3)}"

# 0. Only one build at a time (a second run fails immediately with exit code 75)
if [ -z "${BUILD_LOCKED:-}" ]; then
  exec env BUILD_LOCKED=1 lockf -t 0 /var/run/opnsense-build.lock "$(realpath "$0")" "$@"
fi

BOOTSTRAP_SRC="${BOOTSTRAP_SRC:-/root/08-custom-bootstrap}"
BUCKET="opnsense"                                       # <- adapt to your bucket
S3_ENDPOINT="https://s3.eu-west-par.io.cloud.ovh.net/"  # <- adapt to your region
S3_HOST="s3.eu-west-par.io.cloud.ovh.net"               # <- same value, without https:// nor /
S3_PATH="releases-cloudready"
OFFICIAL="https://pkg.opnsense.org/releases"
MIRROR="https://mirrors.dotsrc.org/opnsense/releases"   # independent copy of the signing key
DRY_RUN="${DRY_RUN:-0}"

die() { echo "ERROR: $*" >&2; exit 1; }

# Long steps run in the background so that a signal interrupts them right away
CHILD=""
run() { "$@" & CHILD=$!; wait "$CHILD"; local rc=$?; CHILD=""; return $rc; }
interrupted() { [ -n "$CHILD" ] && kill "$CHILD" 2>/dev/null; wait 2>/dev/null; die "interrupted"; }

[[ "$VERSION" =~ ^[0-9]+\.[0-9]+(\.[0-9]+)?$ ]] || die "invalid version '${VERSION}' (expected 26.7 or 26.7.3)"
SERIES=$(echo "$VERSION" | cut -d. -f1-2)               # 26.7.3 -> 26.7 (server folders are named by series)

[ -f "$BOOTSTRAP_SRC" ] || die "bootstrap script not found: ${BOOTSTRAP_SRC}"
for cmd in fetch openssl bunzip2 mdconfig qemu-img; do
  command -v "$cmd" >/dev/null || die "missing command: ${cmd}"
done
[ "$DRY_RUN" = 1 ] || command -v aws >/dev/null || die "missing command: aws"

WORK_DIR=$(mktemp -d /tmp/opnsense-build.XXXXXX)
MNT="${WORK_DIR}/mnt"
MD_ID=""
MOUNTED=""

# Always leave the runner clean, whatever step failed
cleanup() {
  set +e
  [ -n "$MOUNTED" ] && umount "$MNT"
  [ -n "$MD_ID" ] && mdconfig -d -u "$MD_ID"
  rm -rf "$WORK_DIR"
}
trap cleanup EXIT
trap interrupted INT TERM HUP

cd "$WORK_DIR"

IMG_BZ2="OPNsense-${VERSION}-nano-amd64.img.bz2"
RAW_IMG="OPNsense-${VERSION}-nano-amd64.img"
SUMS="OPNsense-${VERSION}-checksums-amd64.sha256"
PUBKEY="OPNsense-${SERIES}.pub"
QCOW2_FILE="OPNsense-${VERSION}-cloudready.qcow2"

echo "=== Build OPNsense ${VERSION} (series ${SERIES}) qcow2 Cloud-Ready ==="

# 1. Download the image, its checksums, their signature and the signing key
echo "-> Downloading ${IMG_BZ2}..."
for f in "$SUMS" "${SUMS}.sig" "$PUBKEY" "$IMG_BZ2"; do
  run fetch -q -o "$f" "${OFFICIAL}/${SERIES}/${f}" || die "cannot download ${OFFICIAL}/${SERIES}/${f}"
done
fetch -q -o mirror.pub "${MIRROR}/${SERIES}/${PUBKEY}" || die "cannot download the signing key from ${MIRROR}"

# 2. Verify the signing key (same key on two independent servers) and the signature of the checksums
echo "-> Verifying signature..."
[ -s "$PUBKEY" ] && cmp -s "$PUBKEY" mirror.pub \
  || die "signing key ${PUBKEY} differs between pkg.opnsense.org and the mirror"
openssl base64 -d -in "${SUMS}.sig" -out sums.sig.bin
openssl dgst -sha256 -verify "$PUBKEY" -signature sums.sig.bin "$SUMS" >/dev/null \
  || die "invalid signature on ${SUMS}"

# 3. Verify the image checksum (BSD format: "SHA256 (file) = hash")
echo "-> Verifying checksum..."
EXPECTED=$(awk -v f="(${IMG_BZ2})" '$1 == "SHA256" && $2 == f { print $NF }' "$SUMS")
[ -n "$EXPECTED" ] || die "no checksum for ${IMG_BZ2} in ${SUMS}"
ACTUAL=$(sha256 -q "$IMG_BZ2")
[ "$EXPECTED" = "$ACTUAL" ] || die "invalid checksum for ${IMG_BZ2}, image corrupted or modified"
echo "OK: signature and checksum verified."

# 4. Decompress
run bunzip2 -f "$IMG_BZ2" || die "decompression of ${IMG_BZ2} failed"

# 5. Inject the bootstrap script
echo "-> Injecting 08-custom-bootstrap..."
HOOK="${MNT}/usr/local/etc/rc.syshook.d/early/08-custom-bootstrap"
mkdir -p "$MNT"
MD_ID=$(mdconfig -a -t vnode -f "$RAW_IMG")
mount "/dev/${MD_ID}a" "$MNT"
MOUNTED=1
[ -d "$(dirname "$HOOK")" ] || die "unexpected image layout: $(dirname "$HOOK") not found"
install -m 755 -o root -g wheel "$BOOTSTRAP_SRC" "$HOOK"
cmp -s "$BOOTSTRAP_SRC" "$HOOK" || die "bootstrap injection failed"
umount "$MNT"
MOUNTED=""
mdconfig -d -u "$MD_ID"
MD_ID=""

# 6. Convert raw -> compressed qcow2, and compute its checksum
echo "-> Converting raw -> qcow2..."
run qemu-img convert -f raw -O qcow2 -c "$RAW_IMG" "$QCOW2_FILE" || die "qemu-img convert failed"
qemu-img check -q "$QCOW2_FILE" || die "qemu-img check failed on ${QCOW2_FILE}"
printf '%s  %s\n' "$(sha256 -q "$QCOW2_FILE")" "$QCOW2_FILE" > "${QCOW2_FILE}.sha256"
echo "qcow2 sha256: $(cut -d' ' -f1 "${QCOW2_FILE}.sha256") ($(( $(stat -f %z "$QCOW2_FILE") / 1048576 )) MiB)"

URL="https://${BUCKET}.${S3_HOST}/${S3_PATH}/${QCOW2_FILE}"

if [ "$DRY_RUN" = 1 ]; then
  echo "DRY_RUN: upload skipped. Would publish ${URL} (+ .sha256)"
  exit 0
fi

# 7. Upload to OVHcloud S3 (public read). The .sha256 goes last: if it is there, the image is complete.
echo "-> Uploading to S3..."
run aws --endpoint-url "$S3_ENDPOINT" s3 cp "$QCOW2_FILE" \
    "s3://${BUCKET}/${S3_PATH}/${QCOW2_FILE}" --acl public-read --only-show-errors \
  || die "upload of ${QCOW2_FILE} failed"
run aws --endpoint-url "$S3_ENDPOINT" s3 cp "${QCOW2_FILE}.sha256" \
    "s3://${BUCKET}/${S3_PATH}/${QCOW2_FILE}.sha256" --acl public-read --only-show-errors \
  || die "upload of ${QCOW2_FILE}.sha256 failed"

echo "Done: OPNsense ${VERSION}"
echo "URL: ${URL}"
```

### Bootstrap script — `08-custom-bootstrap`

This file must be placed at `/root/08-custom-bootstrap` on the FreeBSD runner before launching the build script (or pass its path in `BOOTSTRAP_SRC`).

```sh
#!/bin/sh
# OPNsense early boot hook: on the FIRST boot only, replace /conf/config.xml
# with the config.xml passed as OpenStack user_data (config drive), then reboot.

DONE=/root/.bootstrap_done
DEVICE=/dev/iso9660/config-2
MNT=/mnt/configdrive
USER_DATA="${MNT}/openstack/latest/user_data"

# 1. The decision is taken once, at first boot. Never touch the config again afterwards.
[ -f "$DONE" ] && exit 0

# 2. Never overwrite a configuration that is no longer the factory one (protects a running
#    system even if the flag was removed). At first boot the importer has just copied the
#    factory config to /conf/config.xml, and nothing can have changed it yet.
if [ -f /conf/config.xml ] && ! cmp -s /conf/config.xml /usr/local/etc/config.xml; then
    echo "bootstrap: /conf/config.xml is not the factory config, system already configured. Skipped."
    touch "$DONE"
    exit 0
fi

# 3. Wait for the OpenStack config drive (max 10 s)
COUNTER=0
while [ ! -e "$DEVICE" ] && [ $COUNTER -lt 10 ]; do
    sleep 1
    COUNTER=$((COUNTER + 1))
done
if [ ! -e "$DEVICE" ]; then
    echo "bootstrap: no config drive ($DEVICE), normal boot."
    exit 0
fi

# 4. Read user_data
mkdir -p "$MNT"
mount_cd9660 "$DEVICE" "$MNT" || { echo "bootstrap: cannot mount $DEVICE, normal boot."; exit 0; }

if [ ! -f "$USER_DATA" ]; then
    echo "bootstrap: no user_data, normal boot."
    umount "$MNT"
    touch "$DONE"
    exit 0
fi

if ! grep -q '<opnsense>' "$USER_DATA"; then
    echo "bootstrap: user_data is not an OPNsense config.xml, ignored. Normal boot."
    umount "$MNT"
    touch "$DONE"
    exit 0
fi

# 5. Inject (keep the previous config) and reboot so that every service starts on it
[ -f /conf/config.xml ] && cp -p /conf/config.xml /conf/config.xml.pre-bootstrap
cp "$USER_DATA" /conf/config.xml
umount "$MNT"
touch "$DONE"
echo "bootstrap: config.xml injected from user_data. Rebooting..."
reboot
```

---

## Verifying a downloaded image

Images built with this script are published with a `.sha256` file next to them:

```bash
V=26.7
BASE=https://opnsense.s3.eu-west-par.io.cloud.ovh.net/releases-cloudready
curl -fO "${BASE}/OPNsense-${V}-cloudready.qcow2" -fO "${BASE}/OPNsense-${V}-cloudready.qcow2.sha256"
sha256sum -c "OPNsense-${V}-cloudready.qcow2.sha256"     # macOS: shasum -a 256 -c …
```

This proves the image was not corrupted or replaced on the bucket after it was built; it does not replace rebuilding the image yourself. The checksum changes at every build (qcow2 compression is not reproducible), so always compare an image with the `.sha256` published alongside it. Images published before this checksum was introduced have no `.sha256` file.

---

## Pointing to your own image

Once your image is uploaded, pass its URL to the module through the `image_source_url` variable (it overrides the default URL built from `opnsense_version`):

```hcl
module "opnsense_ha" {
  source = "../../modules/firewall/opnsense-ha"

  opnsense_version = "26.7"
  image_source_url = "https://<your-bucket>.s3.<your-region>.io.cloud.ovh.net/releases-cloudready/OPNsense-26.7-cloudready.qcow2"
  # ...
}
```

Replace `<your-bucket>` and `<your-region>` with your values. Changing the URL replaces the Glance image, and therefore the instances that boot from it — plan before applying on a running cluster.

> **Configuration model:** the `hub-simple` templates injected through `user_data` are written for the OPNsense 26.7 model (MVC firewall rules and Source NAT, root `hasync` node). They also load on 26.1, which already ships those models, but the rules then show up in the "new" rules GUI only.
