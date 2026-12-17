# Validation

The runtime checks exercise the [current `clever-csi-v1` HTTP contract](backend-api-v1.md),
which originated at baseline `339e7f0` and now requires the guarded attachment
transport feature. The
[REST proposal dated 2026-10-13](backend-api.md) requires the
[client migration](backend-api.md#client-migration) and a backend implementation;
the existing controller tests do not exercise that proposal.

## Review follow-up on 2026-10-14

The review corrections were checked locally, without applying a cluster change:

- Rust formatting and Clippy with warnings denied passed. The full ordinary
  test run passed **106 tests**: 63 library, 42 controller contract and one gRPC
  transport test. New cases cover exact VM incarnation before discovery,
  legacy reader-only routing, mount-option changes, stale publication intent,
  filesystem growth and retry after interrupted growth.
- `bash deploy/test_linux.sh` passed all nine Linux scenarios. XFS and ext4 now
  also start with a filesystem smaller than its device, containing a known
  payload. Stage/Publish grew the filesystem and preserved its SHA256 before
  any NodeExpand call. The suite still exercises normal expansion and recovery.
- `bash deploy/test_linux.sh sanity` passed **72 specs**, with zero failures,
  30 capability/option skips and one upstream pending spec. Its initial run
  caught an error-code regression for missing incarnation context; that was
  corrected and the complete suite rerun successfully without filtering tests.
- Four Python fault-injection tests passed using
  `python3 -m unittest discover -s deploy/sanity -p 'test_*.py'`. They verify
  attached-device reconciliation after backing growth, observed capacity,
  capacity limits before side effects and preservation of existing contents.
- Helm lint, **11 packaging tests** and deterministic bundle comparison passed.
  These cover independent per-role resource overrides and cluster-specific
  renderer values. They do not enforce scheduling/admission policy in a cluster.
- Both OpenAPI documents validated; the REST proposal passed **187/187 schema
  fixtures**, covering guarded transport selection and legacy shape exceptions.
  These document checks do not implement or validate a real backend.
- The final Docker image was rebuilt and passed `deploy/test_image.py`, including
  CLI validation, filesystem tools, read-only root filesystems and health/readiness
  checks in both roles.

The Linux runners removed their owned loops, containers and scratch/target
volumes, including after the failed initial conformance run. No test containers
or temporary volumes remained. Real platform/QEMU/Ceph ownership, retirement,
fencing and migration admission remain platform integration requirements. The
dated 2026-10-13 results below are historical; their cluster checks were not
repeated for this follow-up.

## Review follow-up on 2026-10-26

This follow-up aligns the driver with the hypervisor volume hot-plug transport
merged on 2026-10-15 and the matching backend change of 2026-10-16.
`cargo fmt` and `cargo clippy --all-targets` were clean. The ordinary test run
passed 107 tests (64 library, 42 controller contract, one gRPC transport); the
new library case covers `NodeGetInfo` `max_volumes_per_node` (default 2048,
configured values echoed, 0 and values outside 1..=2048 refused by
`NodeService::new`), and the serial charset is now `[A-Za-z0-9_-]{1,36}`, so a
serial containing `.` is rejected by the node and by the controller. Both
OpenAPI documents validated and the REST proposal passed 188/188 schema
fixtures, including the new negative serial case. `helm lint`, the packaging
tests and `deploy/render.py --check` passed with the new
`node.maxVolumesPerNode` value rendered in all three phases. Linux loop-device,
sanity-container and image checks were not repeated for this follow-up.

## Review follow-up on 2026-11-13

The backend and hypervisor sources were compared again with the assumptions of
this repository. The hypervisor hot-plug primitive is unchanged since the
previous follow-up and the backend still implements none of the `clever-csi-v1`
endpoints, so neither the driver nor the `clever-csi-v1` documents changed.
Three points of the REST proposal were corrected. The owner path segment of a
Biscuit-authenticated request must use the stored `orga_*` or `user_*` form: a
backend change merged on 2026-11-02 keys its Kubernetes routes on the resolved
owner and answers 400 to any other spelling on its existing token-authenticated
routes. Choosing the `HTTPErrorBody` envelope for the CSI handlers is now
recorded as a decision of the draft: on 2026-10-30 the backend published
`{code, message}` and a message form as the error bodies of its existing
Kubernetes routes. The same backend change gave the published `HTTPErrorBody`
PascalCase context discriminators, `originalStatus`/`originalBody` members and
`{value, reason}` field errors, and made the already nullable `name` of an
operation context required. The proposal's schema copy, error catalogue and
fixtures carried the former snake_case spelling and were aligned with the
published form. Because a published field error carries the rejected value,
the proposal now states when a CSI handler leaves that value empty. The
contract test also checks that every catalogue entry names one of the four
context types a CSI handler emits. The driver reads only the HTTP status and
`code` of an error body, so no driver code changed. `docs/operations.md` also
records the platform's node-image contract published on 2026-11-13 (catalog
plugin images preloaded in every supported node image, immutable plugin
versions; the driver image is not preloaded yet) and the hypervisor's
RBD-support prerequisite. Both OpenAPI documents validated
and the REST proposal passed 206/206 schema fixtures. The ordinary test run
(107 tests), `cargo clippy --all-targets`, `helm lint`, the packaging tests and
`deploy/render.py --check` passed unchanged. Linux loop-device,
sanity-container and image checks were not repeated for this follow-up.

## Review follow-up on 2026-12-07

The backend and hypervisor sources were compared again. The backend still
implements none of the `clever-csi-v1` endpoints and has no attachment route,
and the hot-plug primitive is unchanged, so the driver did not change.
`docs/operations.md` was corrected on one point and completed on another. Since
the hypervisor release of 2026-11-24, a hard reboot is also refused when the
monitor does not answer within 2 s; the page had said that the check was then
skipped. The page now also asks for kernel injection on CSI-eligible nodes: a
guest booting from its own disk may try to boot a hot-plugged volume after a
reboot, because the hypervisor gives the system disk a boot priority only when
volumes are already plugged at boot. A CKE node of a test cluster, inspected
through a node debug pod, booted an injected kernel (`root=/dev/vda1`, no
kernel in `/boot`) from a virtio-blk system disk, and carried no virtio-scsi
controller, so it was not booted with the volume controllers. No volume was
attached and no reboot was tried on that cluster. The v1 contract now also
writes the backend's existing cluster routes with `{ownerId}` and
`{kubernetesId}`. In the REST proposal, the cluster path
parameter is renamed `kubernetesId`, the name of the backend's existing cluster
routes, and the error envelope is recorded as still to be confirmed with the
platform. Both OpenAPI documents validated and the REST proposal passed 206/206
schema fixtures.

## Review follow-up on 2026-12-17

The backend and hypervisor sources were compared again. The backend now has
compute routes that attach a volume to a running VM and detach it, but only
platform operators may call them; it still implements none of the
`clever-csi-v1` endpoints, and the hypervisor's hot-plug transport is
unchanged, so the driver did not change. The backend now serves its Kubernetes
cluster routes a second time on versionless paths,
`/tenants/{id}/kubernetes/clusters/{kubernetesId}`, which answer the error body
`ApiErrorBody` (`code`, `context`, `error`, `requestId`). The REST proposal now
targets that surface:

- the facade moved to `/tenants/{id}/kubernetes/clusters/{kubernetesId}/csi`,
  with the tenant parameter and the identifier patterns those routes publish,
  and the `Bearer` security scheme they declare;
- every error, before or in the handler, answers `ApiErrorBody`, copied from
  the backend's published document. The PascalCase contexts, `HTTPErrorBody`
  and the legacy error forms were removed;
- the codes follow the backend's grammar: `clever.kubernetes.csi.<reason>` for
  the CSI codes, and the backend's generic codes where they exist
  (`clever.core.not-found`, mapped by its `kind`, `bad-request`,
  `validation-failed`, `unsupported-media-type`, `payload-too-large`,
  `too-many-requests`, `service-unavailable`);
- each CSI code carries a closed context (field, resource or operation) that
  never holds a rejected value, and operations with a body declare the 415 and
  422 those routes answer.

The v1 document and the driver keep the `/v4` routes. Both OpenAPI documents
validated and the REST proposal passed 210/210 schema fixtures.

## Proposed REST contract

Run `python3 -m pip install -r deploy/requirements.txt` followed by
`python3 deploy/test_api_contract.py` to reproduce the checked-in
[`backend-contract.json`](../deploy/fixtures/backend-contract.json) fixtures. CI executes
this check alongside deployment validation.

On 2026-10-13, the replacement document passed OpenAPI 3.1 validation and 169
positive/negative schema cases. These covered conditional attachment fields,
filesystem/Block shape, serials and identifiers, UTF-8 byte bounds, snapshot
failure/readiness, bounded public diagnostics, deletion outcomes and pagination
cursors. The byte-bound checks use the documented `x-maxUtf8Bytes` and
`x-maxSerializedBytes` rules in addition to JSON Schema;
ordinary schema tooling does not enforce that extension automatically.

The document's 16 operations and 31 machine codes were also checked for matching
HTTP responses, error catalogue references, version headers, authentication and
operation-specific success bodies. These are local document checks, not
runtime contract tests or evidence of an implemented backend. The required
client migration and platform acceptance tests remain outstanding.

## Rust and real Linux storage tests

Final local checks on 2026-10-13 passed: `cargo fmt --all -- --check`,
`cargo clippy --all-targets --locked -- -D warnings` and
`cargo test --all-targets --locked`. The ordinary test run passed **96 tests**
(55 library, 40 controller contract and one gRPC transport), with the privileged
Linux test explicitly excluded and run separately as described below. The
restored and updated `clever-csi-v1` OpenAPI document also passed
`openapi-spec-validator` validation. The separate REST proposal is covered by
the document checks above, not these runtime tests.

The Rust unit and contract tests exercise persistent node-state recovery,
device identity, mount ownership, read-only access, malformed requests,
controller idempotency keys, Biscuit rotation, response validation, timeouts
and sanitized backend errors. These targeted tests are not exhaustive mutation
coverage: an assertion passing does not prove every guard is independently
exercised. The fake host cannot reproduce all Linux mount/error behavior.
A separate test uses a real Unix-domain socket
and generated CSI gRPC clients. Formatting and Clippy with warnings denied are
part of the required CI checks.

Recovery tests cover re-enumeration, permutations of two and three disks with
publication between stages, and refusal to rebind devices with old, foreign or
nested mounts. Serial tests cover unrelated malformed VPD pages, transport
padding, conflicting identities and the exact 36-character attachment limit.
Unpublish tests verify owned-target removal and retained recovery intent when
cleanup fails. Read-only tests cover filesystem constraints and rejection of a
read-only Block request that would affect an existing writable publication.

`bash deploy/test_linux.sh` successfully ran the privileged integration test
against real Linux loop block devices in a disposable Docker container. It
exercised XFS, ext4 and raw Block: stage, publish, write/read checksum, statistics,
driver restart with persisted state, online growth, unpublish and unstage,
including repeated cleanup calls. A blank adopted disk was rejected without
changing its bytes. Additional cases verify filesystem read-only constraints,
rejection of foreign raw Block binds, removal of published targets and retention
of staging directories. A read-only Block publication requires both the backend
read-only indication and Linux block protection: attempted writes to a real
read-only loop device failed and its checksum remained unchanged. Requesting a
read-only publication on an existing writable attachment was rejected without
changing the writable consumer. The current suite also covers a private copy of
a filesystem mount, unmount blocked in the kernel after its mountinfo entry
disappears, exclusive open refusal, a child retaining the driver lock, and XFS shutdown/EIO followed
by restart and cleanup. Release is also refused after restart when a private
mount survives missing serial discovery, or a device path disappears while
sysfs still reports the device. A custom device directory on ext4 verifies
detection of foreign raw Block binds without scanning unrelated filesystem
targets. The aggregate Linux test passed nine scenarios.

The node now retains pending effects across RPC cancellation and keeps recovery
state until mount commands finish. Its inherited process lock and exclusive-open
check were exercised in the blocked-unmount test. This does not prove absence
of all ordinary raw Block descriptors; backend fencing remains required.

The backing files and mounts were isolated to the test container. The runner
identifies its loop backing files by filesystem device/inode, not a path that
can change when the allocating container disappears. A separate recovery check
removed a freshly allocated loop after destruction of that container. The runner
cleaned its owned loop devices, container and temporary Docker volumes; absence
of remaining test resources was checked. The test is ignored in an ordinary
`cargo test` run and executed explicitly by the `linux-mounts` CI job before
image publication. SCSI VPD serial discovery used a sysfs fixture backed by
real loop devices; this does **not** validate a QEMU virtio-scsi attachment.

Controller contract tests use a mock backend HTTP server implementing the historical
routes and response shapes. The replacement API documents describe a future
contract for both client and backend; neither those mocks nor the runtime
implement it. There has been no end-to-end Ceph provisioning, real VM fencing,
legacy volume migration or billing validation against the backend and hypervisor.

## CSI conformance fixture

`bash deploy/test_linux.sh sanity` builds pinned `csi-sanity` v5.6.0 and the
test-only `examples/csi-sanity-server.rs` in a disposable privileged container.
The combined test server exposes the production Controller and Node services on
one socket; the production binary's separate roles are unchanged. A local Python
backend fixture checks routes/authentication and the allowed-transport guard, creates
new sparse image files, formats them, and attaches only owned loop devices.
Device transport/serial discovery is synthetic; filesystem and block operations
run on Linux. This is neither the proposed REST backend nor real QEMU/Ceph.

On 2026-10-13, **72 specs passed, zero failed, 30 were skipped and one was marked
pending upstream**. Skips follow capabilities/options not advertised by this
driver, including GetCapacity, ListVolumes, GetSnapshot and mutable attributes;
the runner does not filter individual failures. CI runs the same command before
image publication and propagates its exit code. Its loops, container and scratch
volumes were removed after completion. The local log is
`test-results/csi-sanity.log`; CI retains command output in the job log.

## Packaging and isolated cluster smoke

Validated locally on 2026-10-13:

- Docker multi-stage image built successfully with Rust 1.90 / Debian Bookworm.
  The runtime contains mount/umount/blkid/blockdev and XFS/ext4 resize tools. Its
  CLI rejects missing controller settings and an empty node identity. The image
  was rebuilt and smoke-tested after the final node changes.
- With a read-only root filesystem, node mode returned HTTP 200 for `/healthz`
  and `/readyz`. Controller mode as UID/GID 65532 returned health 200 and readiness
  503 when the backend endpoint was unavailable. `deploy/test_image.py` repeats these
  checks; CI runs them before publishing the image.
- Helm default and final-phase lint, chart packaging, eight deployment-contract
  tests and deterministic render comparison passed. Unsupported resource kinds
  are rejected explicitly before ordering the generated bundles.
- Actionlint 1.7.12 accepted the GitHub Actions workflow. Its pinned action SHAs
  were resolved from the official repositories' release tags. The image job
  depends on the separate Linux storage test job; publication is a final
  push-only job with `packages: write`. Pull-request jobs have read-only token
  permissions and do not authenticate to the registry.
- A local image export/load check preserved the tested image ID. Corrupted
  archive checksums and mismatched image IDs were rejected. The publication job
  loads this checked artifact without rebuilding; automatic cancellation is
  limited to pull requests, and automatic `latest` tagging is disabled.
- Sidecar versions were verified against their upstream release tags. Their
  explicit feature flags match the supported contracts: no topology/capacity
  publication, VolumeAttributesClass or group snapshots. Provisioner v5.3.0
  accepts `Topology=false` with a GA feature-gate warning; its gate is not
  locked to the default. These checks do not replace a full sidecar reconciliation
  test against the future backend volume API.
  Runtime flag checks also accepted `--default-fstype=xfs` and
  `--handle-volume-inuse-error=false`. Packaging tests check these flags, the
  controller preflight without sidecars, digest/private-image settings,
  rejection of misspelled values and renderer inheritance of chart defaults.
- All three generated manifest phases (`stage`, `attach`, `final`) passed
  **server-side dry-run** on `csi-migration-tests`. None of those bundles was
  applied to the cluster.

During initial implementation validation, a real Docker-built driver and the
compiled `examples/csi-probe.rs` ran in a
throwaway Debian Bookworm pod on `csi-migration-tests`, in a temporary namespace.
The pod had no service-account token and only emptyDir
volumes. Device discovery, state and kubelet paths pointed to isolated test
directories. No hostPath, registrar, CSIDriver, StorageClass, PV or PVC was created.

Observed responses:

```text
GET /healthz: HTTP/1.1 200 OK
GET /readyz: HTTP/1.1 200 OK
driver=smoke.csi.clever-cloud.com version=0.1.0 ready=true
node_id=smoke-vm-incarnation
SIGTERM removed CSI socket
```

The gRPC probe exercised GetPluginInfo, Probe and NodeGetInfo through the Unix
socket. The test namespace was deleted and `kubectl wait --for=delete` confirmed
completion. This validates runtime startup, transport, identity and shutdown on
the cluster; it does not validate a real backend attachment or a QEMU/Ceph migration.
Local diagnostic notes are in the ignored `test-results/packaging-live-smoke.txt`.

A further isolated test used the final driver with a real Kubernetes 1.36.3
kubelet, external-attacher 4.10.0 and node-driver-registrar 2.15.0, under a unique
CSI name and namespace. An ext4 volume was writable by UID 1000 with fsGroup
2000; its root was `0:2000` mode `2775`, and its file was `1000:2000`. A checksum
survived detach/reattach. A raw Block volume preserved an 18-byte marker and its
device alias was a real bind mount, not a symlink. Kubelet statistics reported
108974080 bytes for the filesystem and 134217728 bytes for Block. The first cycle
also restarted the node plugin with both publications active and preserved their
data. The final cycle repeated the filesystem, block, reattachment and statistics
checks after the last source changes. Cleanup left no owned loop, test mount,
backing file or node registry entry. Test PVs, PVCs, pods, VolumeAttachments,
CSIDriver and RBAC objects were deleted, and the test entry was removed from
CSINode while preserving existing drivers. The test namespace was also removed;
a final API lookup confirmed its absence.

This exercises kubelet and sidecar reconciliation against the real driver, but
still uses a local backend fixture, fresh loop devices and synthetic sysfs transport
identity. It does not validate a real backend, hypervisor, QEMU, Ceph or migration fencing.

The separate `clever-priv` kernel variant follows the existing r100/r200
wrappers and uses their shared configuration and installation hooks. Its three
extra symbols (`SCSI_VIRTIO`, `HOTPLUG_PCI_ACPI`, `BLK_DEV_WRITE_MOUNTED`) were
checked against the existing configuration. The hypervisor hot-plug transport
merged since (2026-10-15) needs `SCSI_VIRTIO` and `BLK_DEV_SD` and no
PCI hotplug; `BLK_DEV_SD` has not been confirmed in the effective
configuration. A full Exherbo Linux build, effective Kconfig validation,
installation and KVM guest hotplug/resize remain release checks; these have not
been run here, and the hypervisor exposes no resize instruction for hot-plugged
volumes, so the online-expansion gate has no backend path to validate against
yet.
