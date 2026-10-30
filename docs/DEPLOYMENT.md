# Public deployment

This repository includes a Render Blueprint for FastAPI and PostgreSQL. It runs in production mode, generates a JWT secret, keeps supplier integrations disabled, and serves the SITE dashboard at `/site`.

## Cost and availability

The Blueprint uses a Starter web service and Render's smallest paid PostgreSQL plan. Render's published pricing lists the smallest PostgreSQL plan at $6/month; Render's guide estimates this combination at about $13/month before usage-based bandwidth or storage. Confirm the current amount in Render before creating services.

Free Render web services sleep after 15 minutes without traffic. Free Render PostgreSQL expires after 30 days and has no backups, so this Blueprint uses a paid database.

## Deploy

1. Sign in to Render and connect the private `joakimjang/c-cube-travelos` GitHub repository.
2. Choose **New → Blueprint**, select this repository and the `deploy/mobile-render` branch, and review the service and database plans.
3. Create the Blueprint. Render generates `CCUBE_JWT_SECRET` and injects the managed PostgreSQL connection string. The first deployment runs migrations.
4. Check `/health`; open the dashboard at `/site`.

The GitHub connection available to this task can prepare the code but does not provide Render account access. The repository owner must connect it in Render and approve the displayed recurring charges.

## Security and phone use

Production requires `CCUBE_ENV=production`, `CCUBE_DEBUG=false`, and a unique `CCUBE_JWT_SECRET` of at least 32 characters. The app fails startup if production uses debug mode or its development signing secret. Supplier integrations remain disabled and in mock mode.

The dashboard shell is publicly viewable, while workflow APIs require a `SITE_MANAGER`, `DMC_OPERATOR`, or `ADMIN` JWT. The repository has no self-registration or production admin bootstrap flow. Before using workflow actions, provision an initial admin through a trusted operations process and create role-scoped users. Do not enable debug mode to bypass access controls.

The dashboard is a workflow scaffold; supplier adapters are mocks and do not perform real bookings.

On Android, open `/site` in Chrome and choose **Install app** or **Add to Home screen**. On iPhone, open it in Safari, tap **Share**, then **Add to Home Screen**. The shell can reopen offline; API actions need a network connection and valid role token.