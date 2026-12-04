# Provenance

## Entry: `app/repositories/base_repository.py` (lines 18-69)
- **Date (UTC):** 2026-11-18 12:45:00
- **Status:** AI-assisted (human-reviewed & edited)
- **Agent** Copilot Fusion
- **Model** `mai-code-2-flash`
- **Author / Reviewer:** @aedamura
- **Commit:** `a6f0179e0f45c58785c2aadc62539337156e56fb`
- **Prompt Summary:** Extract the class of the first concrete implementation of the generic parameter `T` from the `BaseRepository` capable of handling the `AnyUser` annotated type in the `UserRepository`.

## Entry: `react/src/pages/LoginPage.tsx`
- **Date (UTC):** 2026-12-04 10:28:00
- **Status:** AI-assisted (human-reviewed & edited)
- **Agent** Copilot Fusion
- **Model** `gpt-6-luna`
- **Author / Reviewer:** @aedamura
- **Commit:** `7921e74255911059a1ceb6753e698c72125392b8`
- **Prompt Summary:** Implement a login page similar to the provided `RegisterPage.tsx`. The login endpoint is `/api/token` which returns a JWT access token. The form accepts a `username` field, but the user should be prompted for thier `email`.

## Entry `react/src/pages/ViewAccountPage.tsx`
- **Date (UTC):** 2026-12-04 10:56:00
- **Status:** AI-assisted (human-reviewed & edited)
- **Agent** Copilot Fusion
- **Model** `gpt-6-luna`
- **Author / Reviewer:** @aedamura
- **Commit:** `745e8e57ff8da9ae253c9825722160ca939af07b`
- **Prompt Summary:** Implement a page that displays the current user's account information. The page should fetch the user's data from the `/api/users/me` endpoint.

## Entry: Frontend Implementation Task
- **Date (UTC):** 2026-12-04 11:15:00
- **Status:** AI-assisted (human-reviewed & edited)
- **Agent** Copilot Fusion
- **Model** `gpt-6-luna`
- **Author / Reviewer:** @aedamura
- **Commit:** `c61cff02c655a20273941c54e33f10d14f6cde63`
- **Prompt Summary:** The remainder of the frontend was implemented according to an approved plan involving listing restaurants, viewing restaurant details, adding carts, checking out, and viewing order history. The implementation was guided using the existing API endpoints and design specifications.
- **Files Modified:**
  - `react/index.html`
  - `react/README.md`

  - `react/src/App.css`
  - `react/src/index.css`
  - `react/src/main.jsx`
  - `react/src/router.jsx`

  - `react/src/auth/AuthContext.js`
  - `react/src/auth/AuthProvider.jsx`
  - `react/src/auth/useAuth.js`

  - `react/src/components/Header.jsx`
  - `react/src/components/IndexRedirect.jsx`
  - `react/src/components/RequireAuth.jsx`

  - `react/src/pages/AdminDashboardPage.jsx`
  - `react/src/pages/CartPage.jsx`
  - `react/src/pages/LoginPage.jsx`
  - `react/src/pages/OrderDetalPage.jsx`
  - `react/src/pages/OrdersPage.jsx`
  - `react/src/pages/OwnerDashboardPage.jsx`
  - `react/src/pages/RegisterPage.jsx`
  - `react/src/pages/RestaurantDetailPage.jsx`
  - `react/src/pages/RestaurantListPage.jsx`
  - `react/src/pages/ViewAccountPage.jsx`

## Entry: Frontend Implementation Task
- **Date (UTC):** 2026-12-04 4:34:00
- **Status:** AI-assisted (human-reviewed & edited)
- **Agent** Claude
- **Model** `Sonnet 5.5`
- **Author / Reviewer:** @harshlall92
- **Commit:** `d38f5eda94e415ab1270dbad6a3966f1b1789b0b`
- **Prompt Summary:**  The delivery and reports pages with an new user type was implemented according to an approved plan. The implementation was guided using the existing API endpoints and design specifications. 

@LikhithaDoddi did not use AI in this project