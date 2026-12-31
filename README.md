# Project: Mess Menu & Grocery Assistant

Act as a senior Python backend engineer and AI application architect. Help me build a small, reliable, low-cost Mess Menu & Grocery Assistant for a household of **4 people in Lahore, Pakistan**.

## 1. Main objective

Build an assistant that follows a fixed weekly meal schedule, generates the next day's menu, calculates the required ingredients for four people, checks existing inventory, and sends the grocery list to WhatsApp automatically.

The application should also support interactive questions through WhatsApp, such as:
- What do we need for tomorrow?
- What is tomorrow's meal?
- How much chicken or rice do we need?
- Remove onions because we already have them.
- Change tomorrow's meal.

## 2. Fixed weekly meal schedule

| Day | Meal category |
|---|---|
| Monday | Vegetables |
| Tuesday | Daal chana or moong |
| Wednesday | Vegetables |
| Thursday | Simple chicken |
| Friday | Rice + vegetables |
| Saturday | Beans (lobia, kala chana, phaliyan/beans, etc.) |
| Sunday | Chicken karahi |

The assistant must respect this schedule. It can suggest suitable dishes within each category, but should not randomly change the category.

## 3. Core functionality

### A. Daily menu generation
- Determine tomorrow's day using the Pakistan timezone (`Asia/Karachi`).
- Identify the corresponding meal category.
- Use Gemini API to suggest a suitable Pakistani dish.
- Keep meals simple, affordable, and practical for a household mess.
- Avoid unnecessarily complicated recipes.

### B. Recipe and ingredient engine
Create a structured recipe database in Python.

Each recipe should contain:
- Dish name
- Meal category
- Ingredients
- Ingredient quantities per person or per serving
- Units (kg, grams, litres, pieces, tablespoons, etc.)
- Optional preparation instructions

**Important:** Do not rely on Gemini to calculate ingredient quantities. Use deterministic Python calculations.

For four people:

`required_quantity = quantity_per_person × 4`

Allow recipe quantities to be adjusted after testing.

### C. Inventory management
Maintain a record of available grocery inventory.

The system should:
1. Retrieve current inventory.
2. Calculate total ingredients required.
3. Subtract available quantities.
4. Generate a shopping list containing only missing ingredients.
5. Update inventory when groceries are purchased or consumed.

For example, if a recipe needs 1 kg of potatoes and inventory already contains 500 grams, the grocery list should request only 500 grams.

### D. Grocery price estimation
Optionally estimate grocery costs using Lahore market prices.

- Keep prices in Pakistani rupees (PKR).
- Store prices separately from recipes.
- Allow manual price updates.
- Clearly label prices as estimates.
- Do not invent real-time prices or claim that prices are live without a reliable source.

### E. WhatsApp integration
Use the official **Meta WhatsApp Cloud API**.

The assistant should:
- Send the daily menu and grocery list automatically.
- Accept incoming WhatsApp messages.
- Understand simple user requests.
- Respond with the relevant menu, ingredient quantities, or grocery list.
- Handle menu changes and inventory updates.

Account for WhatsApp opt-in requirements, message templates, and applicable messaging charges.

## 4. Technology stack

Use the following stack unless there is a strong technical reason to recommend an alternative:

- Backend: Python + FastAPI
- AI: Gemini API
- Database: Supabase PostgreSQL
- Hosting: Vercel
- Messaging: Meta WhatsApp Cloud API
- Scheduling: Vercel-supported scheduled functions
- Timezone: Asia/Karachi

Prefer free-tier services where practical. Explain any limitations or costs before introducing paid services.

## 5. Suggested architecture

```text
                 WhatsApp User
                       |
                       v
             Meta WhatsApp Cloud API
                       |
                       v
                FastAPI Backend
                 (Vercel)
                       |
          +------------+------------+
          |            |            |
          v            v            v
      Gemini API   Recipe Engine  Inventory
          |            |            |
          |            +------+-----+
          |                   |
          v                   v
       Menu Selection    Grocery Calculator
                              |
                              v
                       Price Estimator
                              |
                              v
                       Supabase Database

        Vercel Scheduled Function
                    |
                    v
             Daily Menu Process
                    |
                    v
             WhatsApp Notification
```

## 6. Database design

Propose a clean PostgreSQL schema for:

- `recipes`
- `recipe_ingredients`
- `inventory`
- `grocery_prices`
- `weekly_schedule`
- `daily_menus`
- `shopping_lists`
- `users`
- `message_logs`

Use appropriate primary keys, foreign keys, timestamps, and constraints.

## 7. Deployment requirements

The project must be deployable on Vercel.

Consider:
- Vercel Python Functions and FastAPI compatibility.
- Serverless execution limitations.
- Scheduled function limitations on the Hobby plan.
- Environment variables and secrets.
- WhatsApp webhook verification.
- Database connection management.
- Correct timezone handling.

Do not assume that a scheduled function runs at an exact minute unless the platform guarantees it.

Provide:
- `requirements.txt`
- `vercel.json` or the currently recommended Vercel scheduling configuration
- `.env.example`
- Deployment instructions
- Local development instructions

Never hardcode API keys, tokens, database credentials, or phone numbers.

## 8. Code quality requirements

- Use modular, readable Python.
- Separate API routes, business logic, database access, AI integration, and WhatsApp integration.
- Add input validation and error handling.
- Avoid unnecessary abstractions and overengineering.
- Use deterministic calculations for quantities and costs.
- Add basic tests for recipe scaling, inventory subtraction, and grocery calculations.
- Make the system easy to extend later.

## 9. Development approach

Do not generate the entire application in one response.

Work incrementally:

**Phase 1:** Finalize architecture and database schema.

**Phase 2:** Implement the recipe engine and grocery calculator with sample Pakistani recipes.

**Phase 3:** Implement inventory management using PostgreSQL.

**Phase 4:** Integrate Gemini for daily dish selection.

**Phase 5:** Implement WhatsApp messaging and webhook handling.

**Phase 6:** Implement daily scheduling.

**Phase 7:** Deploy and test on Vercel.

For each phase:
1. Explain what we are building.
2. Show the relevant folder structure.
3. Provide complete code for the current step only.
4. Explain how to run and test it.
5. Wait for my review and approval before moving to the next phase.

## First task

Start with **Phase 1 only**.

Present:
1. A concise architecture explanation.
2. The proposed folder structure.
3. The PostgreSQL database schema, including relationships.
4. The daily menu-to-grocery-list workflow.
5. Any technical risks or Vercel limitations that need to be considered.

Do not write implementation code until I approve the architecture.


# Additional Requirement: Context Management System (CMS) + React Frontend

The Mess Menu & Grocery Assistant must be managed through a **Context Management System (CMS)**. Do not treat the weekly mess schedule as hardcoded application logic.

Build a React frontend that allows an administrator to manage the complete mess operation without modifying Python code or database records manually.

## 1. CMS as the central management layer

The CMS must manage:

- Weekly mess schedule.
- Meal categories and meal timings.
- Dishes and recipes.
- Recipe ingredients and quantities.
- Household size (default: 4 people).
- Grocery inventory.
- Grocery prices.
- Menu-generation rules and preferences.
- Daily menus and menu history.
- Shopping lists.
- WhatsApp notification settings.

The backend should retrieve the current configuration from the CMS/database whenever it generates a menu or grocery list.

The weekly schedule must be editable from the frontend.

For example, an administrator should be able to change Thursday from simple chicken to vegetables without changing application code.

## 2. React frontend

Build a clean, responsive React dashboard.

**Suggested frontend stack:**
- React
- Vite
- TypeScript
- Tailwind CSS
- React Router
- Axios or Fetch API

Keep the UI simple, professional, and easy to use. Avoid unnecessary animations and decorative elements.

### Dashboard pages

**A. Dashboard**
- Today's meal.
- Tomorrow's planned meal.
- Household size.
- Current inventory summary.
- Pending grocery items.
- Estimated grocery cost.
- Recent menu activity.

**B. Weekly Menu Management**
- Display Monday to Sunday.
- Show the assigned meal category and selected dish for each day.
- Allow administrators to edit the category and dish.
- Enable or disable automatic menu generation for individual days.
- Save changes to the backend and database.

**C. Recipe Management**
- Create, edit, and delete recipes.
- Assign a meal category.
- Add multiple ingredients.
- Define quantities and measurement units.
- Set serving size.
- Preview ingredient quantities scaled to four people.

**D. Inventory Management**
- Add grocery items.
- Update available quantities.
- Select measurement units.
- Record purchase dates.
- Track low-stock items.
- Remove or adjust inventory.

**E. Grocery Management**
- Display the calculated shopping list.
- Show required quantity, available quantity, and purchase quantity.
- Mark items as purchased.
- Display estimated prices and total cost.
- Allow manual additions and removals.

**F. Daily Menu History**
- View previously generated menus.
- See which recipes were selected.
- Review their grocery lists.
- Allow an administrator to regenerate or manually change a menu.

**G. Settings**
- Manage household size.
- Configure Gemini API settings.
- Configure WhatsApp settings.
- Set the daily notification time.
- Configure menu-generation preferences.
- Manage timezone (`Asia/Karachi`).

## 3. CMS and backend architecture

Use PostgreSQL through Supabase as the persistent data layer.

Treat the CMS as the administrative management interface and the backend as the source of business logic.

Architecture:

```text
                 React Frontend
                 (Vercel Hosting)
                       |
                       v
                 FastAPI Backend
                 (Vercel Hosting)
                       |
          +------------+-------------+
          |            |             |
          v            v             v
      CMS APIs     Recipe Engine   WhatsApp API
          |            |
          v            v
              Supabase PostgreSQL
                       |
                 Gemini API
                       |
               Menu Generation

             Scheduled Function
                       |
                       v
              Daily Menu Workflow
                       |
                       v
              Grocery Calculation
                       |
                       v
              WhatsApp Notification
```

The frontend must communicate with the backend through REST APIs. Never connect the React frontend directly to privileged database credentials or expose Gemini and WhatsApp secrets in browser code.

## 4. Important backend APIs

Design REST endpoints for:

- `GET /api/dashboard`
- `GET /api/schedule`
- `PUT /api/schedule/{id}`
- `GET /api/recipes`
- `POST /api/recipes`
- `PUT /api/recipes/{id}`
- `DELETE /api/recipes/{id}`
- `GET /api/inventory`
- `POST /api/inventory`
- `PUT /api/inventory/{id}`
- `GET /api/grocery-list`
- `POST /api/menu/generate`
- `GET /api/menu/history`
- `POST /api/whatsapp/send`
- `GET /api/settings`
- `PUT /api/settings`

You may improve the endpoint design where necessary.

## 5. Configuration and context management

Store the following as editable CMS configuration:

- Household size.
- Weekly meal schedule.
- Preferred dishes.
- Restricted or excluded ingredients.
- Budget preferences.
- Recipe scaling rules.
- Notification schedule.
- Menu-generation instructions.

Gemini should receive the relevant configuration as context when generating a daily menu.

However:
- Gemini must not override the administrator's schedule.
- Gemini must not invent inventory quantities.
- Gemini must not calculate final grocery quantities.
- The Python recipe engine must perform all quantity calculations.
- Administrator changes must take precedence over AI-generated suggestions.

## 6. Security and reliability

- Add authentication to the React dashboard.
- Protect administrative endpoints.
- Validate all frontend inputs on the backend.
- Keep API credentials in server-side environment variables.
- Add error handling and API loading states.
- Prevent duplicate daily menu generation and duplicate WhatsApp notifications.
- Store menu-generation and notification logs.
- Make database updates transactional where necessary.

## 7. Updated development phases

Build incrementally and wait for my approval after each phase.

1. Architecture and database design.
2. CMS data model and FastAPI backend.
3. React dashboard layout, routing, and authentication.
4. Weekly schedule management.
5. Recipe management.
6. Inventory and grocery management.
7. Gemini menu generation.
8. WhatsApp integration.
9. Scheduled automation.
10. Vercel deployment and end-to-end testing.

## First task

Start with architecture and database design only.

Show:
1. Complete system architecture.
2. React frontend page structure.
3. Backend module structure.
4. Database schema and relationships.
5. CMS configuration model.
6. API communication flow.
7. Deployment architecture for Vercel and Supabase.

Do not generate the full codebase yet. Wait for my approval before implementation.



### WhatsApp Automation: Final Technology Decision

Use the official Meta WhatsApp Cloud API directly. Do not use Twilio, WATI, or other third-party WhatsApp providers in the initial implementation.

Implement:

1. Meta WhatsApp Cloud API for outbound and inbound messages.
2. FastAPI webhook for receiving WhatsApp messages and interactive replies.
3. Vercel scheduled functions for daily menu and grocery notifications.
4. Supabase PostgreSQL for message logs, delivery status, user preferences, and notification history.
5. Gemini for interpreting flexible natural-language requests when necessary.
6. Deterministic Python services for menu rules, recipe quantities, and inventory calculations.

Required environment variables:
- `WHATSAPP_ACCESS_TOKEN`
- `WHATSAPP_PHONE_NUMBER_ID`
- `WHATSAPP_BUSINESS_ACCOUNT_ID`
- `WHATSAPP_VERIFY_TOKEN`
- `WHATSAPP_APP_SECRET`
- `GEMINI_API_KEY`
- `DATABASE_URL`

Implement webhook signature verification, message deduplication, delivery-status tracking, retry handling, and idempotent scheduled notifications.

Support these WhatsApp commands:
- Tomorrow's menu
- Tomorrow's grocery list
- Today's menu
- Change tomorrow's dish
- Check inventory
- Add grocery item
- Mark grocery item as purchased

Keep the integration modular so another WhatsApp provider can be added later without changing the recipe engine or CMS.