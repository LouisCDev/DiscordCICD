# Join Watch

A Discord bot that risk-scores every new member, and a React panel that shows them live with
kick, ban and timeout buttons. Runs on AWS (ECS Fargate), defined in Terraform.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the design, security model and costs.

```
backend/            Python: bot (app/bot), API (app/api), shared code, tests, Dockerfile
frontend/           React + Vite panel
infra/bootstrap/    Terraform: state bucket (run once)
infra/terraform/    Terraform: network, ECS, ECR, ALB, CloudFront, S3, DynamoDB, IAM, alarms
.github/workflows/  CI, and deploy on push to main
scripts/            set-secrets.ps1
```

## 1. Create the Discord application

In the [developer portal](https://discord.com/developers/applications):

1. Create an application and copy the **Application ID**.
2. **Bot**: copy the token and turn on **Server Members Intent**. Without it the bot will not start.
3. **OAuth2**: copy the client secret. The redirect URL is added in step 3.

## 2. Create the infrastructure

Needs Terraform 1.10+ and AWS CLI credentials with rights to create these resources.
**This creates billable resources (about $45 a month).**

```powershell
cd infra/bootstrap
terraform init
terraform apply                                   # prints state_bucket

cd ../terraform
Copy-Item backend.hcl.example backend.hcl         # put the bucket name in
Copy-Item terraform.tfvars.example terraform.tfvars   # client ID, github_repository
terraform init -backend-config="backend.hcl"
terraform apply
```

If your account has VPC Block Public Access turned on, set `create_bpa_exclusions = true`. It exempts
only this project's subnets. If it is in ingress-only mode, also set `task_network` to
`nat` (adds a NAT gateway) or `public-bidirectional` (free, but the task subnets are then exempt).

Until the first deploy, the ECS services have no image to run. That is expected.

## 3. Add the secrets and redirect URL

```powershell
./scripts/set-secrets.ps1
```

Then add the `discord_redirect_url` Terraform output under **OAuth2 > Redirects** in Discord.

## 4. Deploy the code

1. Push this repository to GitHub.
2. Under **Settings > Environments**, create `production` and limit it to the `main` branch.
3. Under **Settings > Secrets and variables > Actions > Variables**, create one repository
   variable for each entry in the `github_variables` Terraform output.
4. Run the **Deploy** workflow (or push to `main`).

## 5. Use it

Open the `panel_url` output, sign in with Discord, and use **Add bot to a server**. Then sign out
and in once. In the server, drag the bot's role **above** the roles of members it should be able
to moderate.

## Day to day

- **Code changes:** push to `main`.
- **Infrastructure changes:** `terraform apply`. If you changed container settings (environment,
  CPU, memory), then run the Deploy workflow so ECS picks them up.
- **Changed secrets:** run `set-secrets.ps1`, then restart both services. This also signs everyone out.
  `aws ecs update-service --cluster join-watch --service api --force-new-deployment` (and `bot`).
- **Logs:** CloudWatch, `/ecs/join-watch/api` and `/ecs/join-watch/bot`.
- **Remove everything:** `terraform destroy` in `infra/terraform`. ECR must be emptied first.
  The state bucket is protected on purpose.

## Local development

With Docker: copy `.env.example` to `.env`, fill it in, add
`http://localhost:5173/api/auth/callback` as a redirect in Discord, then `docker compose up`.
Use a separate Discord application from production, so two bots never share a token.

Tests:

```powershell
cd backend
python -m venv .venv
.venv\Scripts\pip install -r requirements-dev.txt
.venv\Scripts\python -m pytest

cd ../frontend
npm ci
npm test
```
