# Deploying to Google Cloud Run

The `Dockerfile` builds the React SPA and runs the FastAPI API (serving the compiled frontend from the same origin, with Alembic migrations executed automatically on startup).

## Architecture for Cloud Run Production

- **Database:** Cloud SQL for PostgreSQL (`DATABASE_URL=postgresql+psycopg://...`) with Alembic migrations (`alembic upgrade head`).
- **Rate Limiting & Shared Cache:** Cloud Memorystore for Redis (`REDIS_URL=redis://HOST:6379/0`) connected via Serverless VPC Access.
- **Persistent Image Storage:** Google Cloud Storage (`STORAGE_BACKEND=gcs`, `GCS_BUCKET=...`, `GCS_PREFIX=uploads/`).
- **Deep Learning Models:** `VISUAL_MODEL_ENABLED=true` (OpenCLIP), `TEXT_MODEL_ENABLED=true` (Sentence-Transformers), `FUSION_MODEL_PATH`, `GNN_MODEL_PATH`. Allocate at least **4 GiB memory / 2 vCPU** when enabling OpenCLIP + Sentence-Transformers in-process.
- **Service Manifest:** See [deploy/cloudrun-service.yaml](../deploy/cloudrun-service.yaml).

## Service Account & IAM Permissions

Create a dedicated service account for Cloud Run:

```bash
PROJECT=your-project
REGION=asia-south1
SA=anvis-runner@$PROJECT.iam.gserviceaccount.com

gcloud iam service-accounts create anvis-runner --display-name="ANVIS AI Cloud Run"

# Grant Cloud SQL, Secret Manager, and GCS object permissions
gcloud projects add-iam-policy-binding $PROJECT --member="serviceAccount:$SA" --role="roles/cloudsql.client"
gcloud projects add-iam-policy-binding $PROJECT --member="serviceAccount:$SA" --role="roles/secretmanager.secretAccessor"

gsutil mb -l $REGION gs://anvis-media-$PROJECT
gsutil iam ch serviceAccount:$SA:roles/storage.objectAdmin gs://anvis-media-$PROJECT
```

## Secrets & Deployment

```bash
gcloud services enable run.googleapis.com artifactregistry.googleapis.com cloudbuild.googleapis.com sqladmin.googleapis.com secretmanager.googleapis.com storage.googleapis.com redis.googleapis.com

printf '%s' "$(python -c 'import secrets;print(secrets.token_urlsafe(48))')" | gcloud secrets create anvis-secret-key --data-file=-
printf '%s' "postgresql+psycopg://anvis:PASSWORD@/anvis?host=/cloudsql/$PROJECT:$REGION:anvis-pg" | gcloud secrets create anvis-database-url --data-file=-
printf '%s' "redis://10.0.0.3:6379/0" | gcloud secrets create anvis-redis-url --data-file=-

gcloud run deploy anvis-ai \
  --source . \
  --region $REGION \
  --service-account $SA \
  --allow-unauthenticated \
  --set-env-vars APP_ENV=production,DEMO_MODE=false,STORAGE_BACKEND=gcs,GCS_BUCKET=anvis-media-$PROJECT,VISUAL_MODEL_ENABLED=true,TEXT_MODEL_ENABLED=true \
  --set-secrets SECRET_KEY=anvis-secret-key:latest,DATABASE_URL=anvis-database-url:latest,REDIS_URL=anvis-redis-url:latest \
  --add-cloudsql-instances $PROJECT:$REGION:anvis-pg \
  --min-instances 1 --max-instances 10 --memory 4Gi --cpu 2
```

## Verify After Deploy

```bash
URL=$(gcloud run services describe anvis-ai --region $REGION --format='value(status.url)')
curl -s $URL/api/health
curl -s $URL/api/system/model-status
```
