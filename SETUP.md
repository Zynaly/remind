# Setup and deployment

## What is in the repo

| Path | Purpose |
|---|---|
| `backend/app/services/cms.py` | Login, settings, weekly schedule, recipes, dashboard |
| `backend/app/services/inventory.py` | Items, stock, price estimates, grocery list |
| `backend/app/services/menu.py` | Menu generation (Gemini), history, "cooked" |
| `backend/app/services/whatsapp.py` | Webhook, sending, message log, daily job |
| `backend/app/core/` | Shared business logic. `engine.py` does all quantity maths |
| `frontend/` | React + TypeScript dashboard |
| `docker-compose.yml` | Local stack |
| `vercel.json` | Production services, routing and schedule |

The four services are separate containers with the same code. Vercel builds each from its own `backend/Dockerfile.<service>`; keep those in step with `backend/Dockerfile`, which Docker Compose uses. They share one PostgreSQL database.

## Run locally

Requires Docker Desktop. `.env` must exist (copy `.env.example` and fill it in).

```sh
docker compose up -d --build
```

Create the admin account (the password is typed hidden and stored only as a hash), then open http://localhost:8080:

```sh
docker compose run --rm --no-deps migrate python -m app.create_admin
```

- Logs: `docker compose logs -f menu whatsapp`
- Stop: `docker compose down` (add `-v` to erase the database)
- Frontend hot reload: `cd frontend && npm install && npm run dev`
- Tests:
  ```sh
  cd backend
  pip install -r requirements-dev.txt
  pytest tests
  ```

Change the email or password later under **Settings**. If you forget it, run `create_admin` again.

## Deploy to Vercel + Supabase

Vercel Services, container runtime and Schedules are all in **beta**, and this configuration has not yet been deployed. Use a preview deployment first.

1. **Supabase:** create a project. Copy the **Transaction pooler** connection string (port 6543).
2. **Create the tables** from your machine. 
   ```sh
   docker compose build migrate
   docker compose run --rm --no-deps -e DATABASE_URL="<supabase url>" migrate
   docker compose run --rm --no-deps -e DATABASE_URL="<supabase url>" migrate python -m app.create_admin
   ```
3. **Vercel:** import the GitHub repository. Set the Framework Preset to **Services**.
4. **Environment variables:** add everything in `.env.example`, with `DATABASE_URL` set to the Supabase string. Do not set `MENU_SERVICE_URL`; the service binding in `vercel.json` provides it.
5. Deploy, then check: sign in, generate a menu, and change a dish by WhatsApp (this exercises the service-to-service call).

Container functions are billed on Fluid compute usage. Check your plan's included allowance.

## Connect WhatsApp

1. In Meta for Developers, create a Business app and add the WhatsApp product.
2. Put these in `.env` and in Vercel:
   - `WHATSAPP_ACCESS_TOKEN` (use a permanent system-user token; the test token expires in a day)
   - `WHATSAPP_PHONE_NUMBER_ID`
   - `WHATSAPP_BUSINESS_ACCOUNT_ID`
   - `WHATSAPP_APP_SECRET`
3. Webhook URL: `https://<your-domain>/api/whatsapp/webhook`. Verify token: your `WHATSAPP_VERIFY_TOKEN`. Subscribe to the `messages` field.
4. In the dashboard, open **Settings**, add household numbers (`923001234567` format) and enable the daily message. Only these numbers can use the bot.
5. For the daily message, create this template in WhatsApp Manager → Message templates.

   - **Name:** `daily_mess_menu` · **Category:** Utility · **Language:** English (`en`)
   - **Body:**

     ```
     Assalam o Alaikum! 🍽️

     Here is the mess plan for {{1}}.

     🍲 *Dish:* {{2}}

     🛒 *To buy:* {{3}}

     Reply *help* to change the dish or update the list. Happy cooking! 👩‍🍳
     ```
   - **Footer:** `Mess Assistant • Ghar ka khana`
   - **Sample values:** `Friday 01 Jan`, `Matar Pulao`, `Basmati rice 700 g • Peas 400 g • Onion 250 g`

   After Meta approves it, enter `daily_mess_menu` and `en` in **Settings**. Without a template, Meta delivers messages only within 24 hours of the recipient's last message. Template messages may be charged.

### Commands

`tomorrow's menu`, `today's menu`, `grocery list`, `how much rice`, `check inventory`, `change dish`, `change dish to aloo gobi`, `add 2 kg onion`, `bought onion`, `bought all`, `remove onion`. Other phrasings, including Roman Urdu, are interpreted by Gemini.

## How it behaves

- The weekly schedule decides the category. Gemini only picks among your saved recipes in that category.
- If Gemini fails, the least recently cooked dish is chosen.
- Grocery quantity = recipe quantity scaled to the household, minus stock. Today's uncooked meal keeps its stock reserved.
- Press **Cooked** in History to deduct a meal from inventory.
- The daily job runs every 15 minutes and sends once per number per day after your chosen time.

## Before relying on it

- Starter recipe quantities and prices are rough estimates. Review them in the dashboard. Prices are not live market rates.
- Sign-in pauses for 15 minutes after 10 failed attempts. Still use a long password.
- Tables are created by the seed script. There is no migration tool yet, so later column changes need one (for example Alembic).
