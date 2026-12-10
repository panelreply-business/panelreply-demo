# Protected owner test deployment

Prepared December 6, 2026. Dom authorized preparing and deploying his personal test links. This configuration creates two separate services from the existing development branch. It does not merge main, resume the historical demos, activate an AI provider, send messages, or open a customer pilot.

## Resources and cost

| Service | Entrypoint | Compute | Persistent directory | Disk |
| --- | --- | --- | --- | --- |
| `panelreply-callback-owner-test` | `hosted-callback-server.cjs` | `0.5c-512mb` | `/var/data/callback` | 1 GB |
| `panelreply-spreadsheet-owner-test` | `hosted-spreadsheet-server.cjs` | `1c-2g` | `/var/data/spreadsheet` | 1 GB |

Both services use Docker, region `ohio`, one instance, and a separate disk mounted at `/var/data`. The service names are configuration names, not verified URLs. Record the URLs returned by Render after creation.

The [current Render price page](https://render.com/pricing.md) lists $7/month for `0.5c-512mb`, $25/month for `1c-2g`, and $0.25 per GB per month for persistent disks. The planned incremental compute/storage total is $32.50/month before tax, usage overages, or any existing workspace charges. Compute is prorated to the second. This configuration requests no workspace upgrade. These prices were retrieved on December 6, 2026.

The spreadsheet service starts at 2 GB because its existing OCR worker permits up to 1 GiB of address space in addition to Node and image buffers, with inputs up to 16 million pixels. This is capacity headroom, not a claim that hosted performance has passed. The callback service does not start an OCR worker.

## Access and application boundaries

These are internet-reachable HTTPS web services protected by the existing owner sign-in. They are not Render private-network services. There is no public signup. Each database has one owner named `dom` and one synthetic business named `Dom owner test`.

Each fixed entrypoint derives its exact HTTPS origin from Render's documented `RENDER_EXTERNAL_HOSTNAME`. `PANELREPLY_OWNER_TEST_ORIGIN` is an optional explicit HTTPS override for a separately configured hostname. The Blueprint does not set that override. Neither request headers nor URL parameters can choose the product, origin, owner, data path, or provider.

The shared handler retains the exact Host/Origin checks, CSRF checks, Secure HttpOnly SameSite=Strict product-specific cookies, and the product route allowlist. Render terminates HTTPS and forwards HTTP to the container on `0.0.0.0:10000`. The application does not infer trust from forwarded headers. The [Render health-check documentation](https://render.com/docs/health-checks.md) states that probes use the service's `onrender.com` Host when no custom domain exists, so `/health` needs no Host exception.

The old `panelreply-demo` and `panelreply-ai` services remain outside this Blueprint and suspended.

## Source and credentials

Blueprint file: `render.owner-test.yaml`.

Repository: `https://github.com/panelreply-business/panelreply-demo`.

Branch: `feature/interactive-dual-product-site`.

For each service, supply one manual environment variable during creation:

| Key | Value source |
| --- | --- |
| `PANELREPLY_OWNER_PASSWORD_HASH` | A separate salted hash returned by `workspace/auth.cjs` `hashPassword()` for the owner's password |

Never pass the plaintext password in a command argument, environment variable, Blueprint, repository file, build argument, or log. Keep the plaintext only in the approved private credential handoff. The existing hasher accepts 15–128 characters and produces the fixed scrypt format validated by the hosted bootstrap. Even the resulting hash belongs in Render's secret configuration, not in this file.

`sync: false` marks the hash as manually supplied. It does not create a credential. Render only applies that prompt on initial Blueprint creation. A later secret change must be applied to the intended service explicitly. Do not use `generateValue` for this field because a random platform token is not a valid scrypt record.

On first startup, the hosted bootstrap creates the fixed owner only in a fresh, product-bound directory. Subsequent startup validates the binding and existing account and does not reset its password. Existing unmarked databases are refused. Password resets use the existing operator recovery procedure and session revocation. Changing the bootstrap environment value is not a password-reset operation.

## Deployment sequence

1. Review and test the changed source, then commit and publish it to the existing development branch. Record the exact commit. Render reads the remote Blueprint and Dockerfile, not uncommitted local files.
2. Create a new Blueprint using `render.owner-test.yaml` and that branch. Set the Blueprint's own `autoSync` setting to `false`. This is a Render Blueprint setting, not a valid top-level YAML property.
3. Inspect its proposed plan. It must create only the two named owner test services and their 1 GB disks in Ohio. Supply the two secret hash values against their exact service names.
4. Apply the reviewed plan under Dom's owner-testing authorization. Capture the new service IDs and deployment IDs. Neither existing demo should appear in the changes.
5. Verify the services retain `autoDeployTrigger: off`, one instance, the intended Docker command, the intended branch, and the two separate disks. Top-level preview environments are off. Independent service previews are disabled by omitting their generation setting. Verify the resulting platform state as well as this file.
6. Wait for each specific deployment to reach `live`, then verify it through its returned HTTPS URL. An accepted deploy request or successful build is not a working link.
7. Check the actual deployed commit and keep a record of the package versions in the build log. Re-read Blueprint `autoSync: false` and both services' automatic-deploy/preview settings after creation.

Do not configure `preDeployCommand` to initialize the database. Render disks are accessible only to the running instance, not builds, pre-deploy commands, or one-off jobs. Initialization occurs during the fixed startup path after the mount exists.

## Container and disk behavior

`Dockerfile.owner-test` pins the official Node 24.22.3 Debian Bookworm slim image by registry digest. The digest was verified against [the official image tag](https://hub.docker.com/v2/repositories/library/node/tags/24.22.3-bookworm-slim). It builds Bubblewrap 0.12.0 from the same exact upstream commit used by the repository's native CI gate: `2a76602a8c71f36c1527cf9fc3417d9149822e0c`.

Compiler tools and the Bubblewrap source remain in the build stage. The runtime includes Tesseract 5, English/orientation language data, Python/Pillow, util-linux, and the required runtime libraries. Debian packages are resolved from the distribution repositories during build and their installed versions are printed. The Node image and Bubblewrap source are pinned, but this does not claim that every future image build has identical package bytes.

The image keeps application source at `/opt/panelreply`, outside the OCR worker's read-only `/usr` runtime mount. Source and startup scripts remain root-owned. The Docker context uses an allowlist and explicit source copies. It excludes local databases, environment files, Git history, and reports. Render-injected secret files are not copied into the runtime image. No secret build arguments are declared.

The initial container process has one narrow privileged action: prepare the missing fixed product subdirectory on the mounted `/var/data` disk. It verifies the mount, rejects symlink parents or parents that permit group/world writes, and refuses an unsafe existing product directory. For a new directory it uses an open non-following directory descriptor, changes only that new directory's owner, and checks its identity. Existing paths are never repaired, chmodded, or chowned.

The preparation process runs with an empty environment and a fixed Node command so Node preload settings cannot run as root. Startup then drops to UID/GID 1000, clears supplementary groups and capabilities, and applies no-new-privileges before executing the fixed product entrypoint. The database directory is 0700. Existing application rules require 0600 database, binding, and sidecar files. A missing disk fails startup rather than placing records in ephemeral storage.

## Native extraction verification

Hosted spreadsheet startup explicitly uses `isolation: 'required'`. It cannot fall back to resource-limits-only OCR. The pinned non-setuid Bubblewrap binary does not establish that the Render host allows its required user, network, PID, IPC, UTS and cgroup namespaces.

The current Render references do not guarantee that namespace combination. The selected deployed host must supply the evidence. If readiness reports extraction unavailable, preserve that result and its reason. Manual correction, saving images, and export can still be tested, but do not describe the label-extraction workflow as verified.

On the deployed spreadsheet instance, run the existing `scripts/test-ocr-isolation.cjs` verifier under the same unprivileged identity and capability restrictions as the app. The image includes its synthetic label and diagnostics. Save the JSON result from the exact deployed source. All six native checks must pass before claiming that host's isolation acceptance. A successful engine-version probe, a local test on another host, or one successful extraction does not replace those checks.

Do not enable privileged Docker mode, change host kernel/security policy, install a setuid binary, weaken the seccomp policy, or retry without required isolation to make extraction run. A confirmed platform restriction requires a reviewed alternative host or worker architecture. No external OCR or AI provider is enabled by this deployment.

After the native gate, use the owner spreadsheet session to upload `tests/fixtures/panels/complete.png`, save it, extract the text, correct the candidate fields, save/reopen the project, and download CSV/XLSX. Check the original file-picker journey in Dom's actual Safari as a separate observation. This does not erase the unresolved automated Safari result.

## Link acceptance

For each returned service URL:

- Confirm `/health` identifies the correct product and `/login` loads over HTTPS.
- Confirm anonymous reads cannot access records and the other product's routes remain denied.
- Sign in as `dom` with the privately supplied password and verify the secure product cookie.
- Complete its synthetic save/reopen journey. For callback, schedule and reschedule a task. For spreadsheet, save an image, correct a row, and export both file formats. Record the separate OCR result.
- Restart the service on the same source and confirm the same records survive and the owner password remains unchanged.
- Record the actual URLs, source commit, deploy IDs, verification results and remaining limits. Supply the two `/login` links only after they work.

## Backup and updates

Each service has its own SQLite records, image storage, and product binding. Use the existing encrypted, product-specific backup and restore tools before a schema-changing update. Retain the archive outside that same disk and verify restoration into a new directory. Offsite scheduled recovery is a separate unfinished operating capability. Render disk snapshots are not application-consistent SQLite backups.

Disk-backed services run one instance and briefly stop during deployment. Do not enable scaling. Disk capacity can increase but cannot decrease. Keep service auto-deploy and Blueprint auto-sync off so daily development pushes do not replace Dom's test version.

## Validation at preparation time

The YAML passes the current [Render JSON Schema](https://render.com/schema/render.yaml.json). The embedded preparation JavaScript and startup shell pass syntax checks. Docker, Podman, and the Render CLI are not installed in the preparation environment. No local container build, platform-aware Blueprint validation, or hosted native OCR success is claimed by these preparation checks. The deployment operator must preserve the actual Render build, plan, startup, and application results.

## Platform references checked

- [Blueprint specification](https://render.com/docs/blueprint-spec.md)
- [Compute plans](https://render.com/docs/compute-plans.md)
- [Pricing](https://render.com/pricing.md)
- [Persistent disks](https://render.com/docs/disks.md)
- [Docker](https://render.com/docs/docker.md)
- [Environment configuration](https://render.com/docs/configure-environment-variables.md)
- [Platform environment variables](https://render.com/docs/environment-variables.md)
- [Web services and HTTPS forwarding](https://render.com/docs/web-services.md)
- [Deployment lifecycle](https://render.com/docs/deploys.md)
- [Health checks](https://render.com/docs/health-checks.md)
