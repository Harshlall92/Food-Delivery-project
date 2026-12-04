# Food Delivery React frontend

This Vite application provides customer, restaurant-owner, and limited admin screens for the Food Delivery API.

## Run locally

1. Start the FastAPI backend from the repository root:

   ```powershell
   uvicorn app.main:app --reload
   ```

2. In `expF\react`, install the Node dependencies and start Vite:

   ```powershell
   npm install
   npm run dev
   ```

Vite proxies `/api` requests to `http://127.0.0.1:8000`. Login and account creation are public. Application pages require a valid authenticated session and, where applicable, the matching user role. Backend authorization remains authoritative.

## Main workflows

- Customers can browse/search/filter restaurants, inspect menus, add items, place orders, view order history/details, and manage their profile and saved addresses.
- Restaurant owners can create or edit their restaurant, manage menu items, and view/update order statuses.
- Admins can view restaurants and orders and edit restaurant details using operations supported by the current API.

## Current API limitations

- The cart API supports creating a cart with its first item, adding more items, retrieving it, checking out, and deleting the entire cart. It does not expose an operation to change or remove an individual cart item; the UI reflects that limitation.
- Admin screens are limited to existing endpoints; there is no complete user-management interface/API.
- The SRS describes older restaurant search/filter paths and methods in places. The frontend follows the current FastAPI routes under `/api`.

## Checks

Run the frontend lint and production build from `expF\react`:

```powershell
npm run lint
npm run build
```
