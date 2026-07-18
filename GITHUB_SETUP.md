# Upgrade the existing GitHub repository

The strongest portfolio story is to preserve the original repository history and show the transformation from the basic assignment into SupplyOps.

## Recommended repository settings

- **Repository name:** `supplyops`
- **Description:** `Inventory, purchasing, receiving, forecasting, and stock-control operations platform.`
- **Website:** Add the deployed URL after hosting it.
- **Topics:** `fastapi`, `postgresql`, `inventory-management`, `supply-chain`, `docker`, `sqlalchemy`, `rest-api`, `pytest`, `github-actions`, `forecasting`

## Replace the existing project while preserving its history

```bash
git clone https://github.com/Charliedevc/Supply-chain.git
cd Supply-chain
```

Delete the old project files, but keep the hidden `.git` folder. Copy all files from this SupplyOps package into the cloned folder, then run:

```bash
git add -A
git commit -m "Transform inventory prototype into SupplyOps platform"
git branch -M main
git push origin main
```

On GitHub, open **Settings → General → Repository name**, rename `Supply-chain` to `supplyops`, and update the description and topics above.

## Pin it effectively

After the repository is updated:

1. Open your GitHub profile.
2. Select **Customize your pins**.
3. Pin `supplyops` near AssureAI, AccessFlow, and Deviation Copilot.
4. Make sure the dashboard screenshot is visible near the top of the README.
5. Add a live deployment URL when available.

## Before deploying

- Replace the default admin password.
- Generate a strong `SECRET_KEY`.
- Use managed PostgreSQL credentials.
- Set `ENVIRONMENT=production`.
- Run the test suite.
