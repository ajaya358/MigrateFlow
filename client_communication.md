**To:** IT Director, GlobalHealth Corp  
**Subject:** Legacy Patient Data Migration — Deployment and Data Quality Summary

Dear IT Director,

MigrateFlow reads your legacy patient export, validates and normalizes each record, and submits the latest version for each patient when it passes validation. It also produces a migration report and a list of rejected or unresolved records for follow-up.

From the project directory, build the container and run it using the following commands in PowerShell:

```powershell
docker build -t migrateflow-etl:1.0.0 .
docker run --rm --env-file .env --mount "type=bind,source=$((Resolve-Path './data/input').Path),target=/data,readonly" --mount "type=bind,source=$((Resolve-Path './data/output').Path),target=/output" migrateflow-etl:1.0.0
```

Set `SHC_API_URL` and `SHC_API_TOKEN` in the local environment file using the endpoint and credentials issued for your deployment. Place the input file at `data/input/patients.csv`, or set `CSV_PATH` to its container path. Mount the input directory read-only and grant the container’s runtime user, UID 10001, write access to the output directory. Add `--dry-run` after the image name to validate the export without sending patient records.

In the synthetic assessment run, the utility processed nine source rows, removed two older duplicates, repaired one incorrectly quoted balance, and normalized all seven remaining patients. The local simulator accepted all seven. Optional missing contacts were left blank in the source and represented as null in the output. The utility also standardized dates and parsed currency amounts without exchange conversion. A live migration requires the actual SHC API contract and credentials.

I recommend updating the source system to produce a schema-validated CSV export that uses ISO 8601 dates, UTC timestamps, consistent numeric formatting, and standard CSV quoting. This would reduce manual review and make repeated exports more reliable.

Regards,  
MigrateFlow | SHC Technologies Technical Assessment
