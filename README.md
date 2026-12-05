# Pilates Princesses' Food Delivery Application

COSC 310 - Software Engineering
Team Name: Pilates Princesses

The Pialtes Princesses Food Delivery Application is a REST API that can retrieve all restaurants stored in a JSON restaurants database.

## Installation & Setup

Follow these steps to set up the project locally.

### Prerequisites

- **Python**: Version 3.14.7 is required. Download it [here](https://www.python.org/downloads/release/python-3147/).

### Step-By-Step Instructions

#### 1. Clone the Repository

If you have Git installed:

```bash
git clone https://github.com/Harshlall92/Food-Delivery-project
cd Food-Delivery-project
```

If you don't have Git installed, click on the green `<> Code` button on the right side of the screen, then scroll down and click `Download ZIP`. Extract the project in your file explorer and open it in your preferred IDE (VSCode).

#### 2. Create a Virtual Environment

Once the project is open in your IDE, open a terminal.

If your terminal is not in the project directory, use:

```bash
cd path/to/project
```

Once the terminal is in the project directory use:

```bash
python -m venv .venv
```

to create the virutal environment.

#### 3. Activate the virual environment

- **Windows (PowerShell)**:

```bash
.\.venv\Scripts\Activate.ps1
```

- **Windows (Command Prompt)**:

```cmd
.venv\Scripts\activate.bat
```

- **macOS / Linux**:

```bash
source venv/bin/activate
```

#### 4. Install Dependencies

Install the required packages listed in `requirements.txt`:

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

## Running the Application

The app has two parts that run at the same time, each in its own terminal.

**1. Backend (FastAPI)**: from the project root, with the virtual environment activated:

```bash
uvicorn app.main:app --reload
```

The API runs at http://127.0.0.1:8000 and its documentation at http://127.0.0.1:8000/docs.

The backend reads `SECRET_KEY`, `ALGORITHM` and `ACCESS_TOKEN_EXPIRE_MINUTES` from a `.env` file in the project root. Ask a teammate for the values; `.env` is in `.gitignore` and must not be committed.

**2. Frontend (React)**: requires Node.js (LTS). In a second terminal:

```bash
cd expF/react
npm install
npm run dev
```

`npm install` is only needed the first time and after dependencies change. Open the address Vite prints (usually http://localhost:5173). Requests to `/api` are forwarded to the backend on port 8000, so keep the backend running.

## Running with Docker (M3 release)

The release is two containers: the FastAPI backend and the React frontend (built and served by nginx). Copies of the Docker files are in `docs/milestone3/`.

**From the image files (no rebuild needed):**

```
docker load -i backend-m3.tar
docker load -i frontend-m3.tar
docker compose up
```

**Or build from source:**

```
docker compose up --build
```

**Open:**

- Frontend: http://localhost:3000
- API docs (Swagger): http://localhost:8000/docs

Note: the logs show `0.0.0.0:8000`. That only means the server accepts connections from outside the container; it is not an address you can open in the browser. Use `localhost` instead.

Stop with `Ctrl + C`, or run `docker compose down`.

### API Endpoint Paths

API documentation can be found at: `/docs`

- `GET /` - Returns the home page for UI
- `GET /health` - Returns a health check message.
  - **Responses:**
  - `200 OK` - Returns a JSON object with a message indicating that the API is healthy.
  - `400 Bad Request` - The request is malformed, missing required parameters, or the user is inactive
  - `401 Unauthorized` - The user is not authenticated
  - `403 Forbidden` - The user does not have permission to access the resource (is not an admin)

- `GET /restaurants` - Return the restaurant page
- `GET /restaurants/new` - Return the create new restaurant page
- `GET /restaurants/{restaurant_id}` - Return the detail to a specfic restaurant
- `GET /update-restaurjants/{restaurant_id}` - Returns the update new restaurant page

- `GET /api/token` - Returns a JWT access token for authenticated users.
  - **Request body** (`OAuth2PasswordRequestForm`): `{"username": str, "password": str}`
  - Note that the form data accepts a `username` field, but the API uses the `email` field for authentication. The `username` field should contain the user's email address.
  - **Responses:**
    - `200 OK` - Returns a JSON object with the access token and token type.
    - `400 Bad Request` - The request is malformed, missing required parameters, or the user is inactive
    - `401 Unauthorized` - The user is not authenticated
    - `403 Forbidden` - The user does not have permission to access the resource (is not an admin)

#### Restaurant API Endpoints

Endpoints for creating, retrieving, updating, and deleting restaurants are available under the `/api/restaurants/` path.

**Root:** `/api/restaurants`

- `GET /` - Retrieves a list of all restaurants.
  - **Permitted roles:** Customer, Admin
  - **Request body:** None
  - **Responses:**
    - `200 OK` - Returns a list of `Restaurant` objects.
    - `400 Bad Request` - The request is malformed, missing required parameters, or the user is inactive
    - `401 Unauthorized` - The user is not authenticated
    - `403 Forbidden` - The user does not have permission to access the resource (is not a customer or admin)

- `GET /search` - Retrieves restaurants that contain the given name.
  - **Permitted roles:** Customer, Admin
  - **Query parameter:** `name` (string)
  - **Request body:** None
  - **Responses:**
    - `200 OK` - Returns a list of `Restaurant` objects matching the search criteria.
    - `400 Bad Request` - The request is malformed, missing required parameters, or the user is inactive
    - `401 Unauthorized` - The user is not authenticated
    - `403 Forbidden` - The user does not have permission to access the resource (is not a customer or admin)
    - `404 Not Found` - No restaurants found matching the search criteria
    - `422 Unprocessable Entity` - The request body is invalid or missing required fields

- `GET /filter` - Retrieves restaurants that serve the given cuisine.
  - **Permitted roles:** Customer, Admin
  - **Query parameter:** `cuisine` (string)
  - **Request body:** None
  - **Responses:**
    - `200 OK` - Returns a list of `Restaurant` objects serving the given cuisine.
    - `400 Bad Request` - The request is malformed, missing required parameters, or the user is inactive
    - `401 Unauthorized` - The user is not authenticated
    - `403 Forbidden` - The user does not have permission to access the resource (is not a customer or admin)
    - `404 Not Found` - No restaurants found serving the given cuisine
    - `422 Unprocessable Entity` - The request body is invalid or missing required fields

- `POST /` - Creates a new restaurant.
  - **Permitted roles:** Restaurant Owner, Admin
  - **Request body** (`RestaurantCreate`): `{ "name": str, "address": str, "cuisine": str }`
  - **Responses:**
    - `201 Created` - Returns the created `Restaurant` object.
    - `400 Bad Request` - The request is malformed, missing required parameters, or the user is inactive
    - `401 Unauthorized` - The user is not authenticated
    - `403 Forbidden` - The user does not have permission to access the resource (is not an admin)
    - `422 Unprocessable Entity` - The request body is invalid or missing required fields
- `GET /me` - Retrieves the full details of the restaurant owned by the user
  - **Permitted roles:** Restaurant Owner
  - **Request body:** None
  - **Responses:**
    - `200 OK` - Returns the `Restaurant` object owned by the user.
    - `400 Bad Request` - The request is malformed, missing required parameters, or the user is inactive
    - `401 Unauthorized` - The user is not authenticated
    - `403 Forbidden` - The user does not have permission to access the resource (is not a restaurant owner)
    - `404 Not Found` - The restaurant owned by the user does not exist
- `PATCH /me` - Partially updates the details of the restaurant owned by the user.
  - **Permitted roles:** Restaurant Owner
  - **Request body** (`RestaurantUpdate`): `{ "name": str (optional), "address": str (optional), "cuisine": str (optional) }`
  - **Responses:**
    - `200 OK` - Returns the updated `Restaurant` object.
    - `400 Bad Request` - The request is malformed, missing required parameters, or the user is inactive
    - `401 Unauthorized` - The user is not authenticated
    - `403 Forbidden` - The user does not have permission to access the resource (is not a restaurant owner)
    - `404 Not Found` - The restaurant owned by the user does not exist
    - `422 Unprocessable Entity` - The request body is invalid

- `GET /{restaurant_id}` - Retrieves the full details of a specific restaurant, including its name, address, cuisine, and menu items.
  - **Permitted roles:** Customer, Admin
  - **Path parameter:** `restaurant_id` (string)
  - **Request body:** None
  - **Responses:**
    - `200 OK` - Returns the `Restaurant` object with its menu items.
    - `400 Bad Request` - The request is malformed, missing required parameters, or the user is inactive
    - `401 Unauthorized` - The user is not authenticated
    - `403 Forbidden` - The user does not have permission to access the resource (is not a customer or admin)
    - `404 Not Found` - The restaurant with the given ID does not exist
- `PATCH /{restaurant_id}` - Partially updates the details of a specific restaurant, including its name, address, and cuisine.
  - **Permitted roles:** Admin
  - **Path parameter:** `restaurant_id` (string)
  - **Request body** (`RestaurantUpdate`): `{ "name": str (optional), "address": str (optional), "cuisine": str (optional) }`
  - **Responses:**
    - `200 OK` - Returns the updated `Restaurant` object.
    - `400 Bad Request` - The request is malformed, missing required parameters, or the user is inactive
    - `401 Unauthorized` - The user is not authenticated
    - `403 Forbidden` - The user does not have permission to access the resource (is not an admin)
    - `404 Not Found` - The restaurant with the given ID does not exist
    - `422 Unprocessable Entity` - The request body is invalid

##### Menu Item API Endpoints

- `POST /{restaurant_id}/menu` - Creates a new menu item for a specific restaurant.
  - **Permitted roles:** Restaurant Owner, Admin
  - **Path parameter:** `restaurant_id` (string)
  - **Request body** (`MenuItemCreate`): `{ "name": str, "description": str, "price": float }`
  - **Responses:**
    - `201 Created` - Returns the created `MenuItem` object.
    - `400 Bad Request` - The request is malformed, missing required parameters, or the user is inactive
    - `401 Unauthorized` - The user is not authenticated
    - `403 Forbidden` - The user does not have permission to access the resource (is not a restaurant owner or admin) or the restaurant is not owned by the user
    - `404 Not Found` - The restaurant with the given ID does not exist
    - `422 Unprocessable Entity` - The request body is invalid or missing required fields

- `PATCH /{restaurant_id}/menu/{menu_item_id}` - Partially updates the details of a specific menu item for a specific restaurant.
  - **Permitted roles:** Restaurant Owner, Admin
  - **Path parameters:** `restaurant_id` (string), `menu_item_id` (string)
  - **Request body** (`MenuItemUpdate`): `{ "name": str (optional), "description": str (optional), "price": float (optional) }`
  - **Responses:**
    - `200 OK` - Returns the updated `MenuItem` object.
    - `400 Bad Request` - The request is malformed, missing required parameters, or the user is inactive
    - `401 Unauthorized` - The user is not authenticated
    - `403 Forbidden` - The user does not have permission to access the resource (is not a restaurant owner or admin) or the restaurant is not owned by the user
    - `404 Not Found` - The restaurant or menu item with the given IDs does not exist
    - `422 Unprocessable Entity` - The request body is invalid or missing required fields

#### User API Endpoints

Endpoints for user-related operations are available under the `/api/users/` path.

**Root:** `/api/users`

- `GET /me` - Retrieves the details of the currently authenticated user.
  - **Permitted roles:** Customer, Restaurant Owner, Admin
  - **Request body:** None
  - **Responses:**
    - `200 OK` - Returns the `User` object of the currently authenticated user.
    - `400 Bad Request` - The request is malformed, missing required parameters, or the user is inactive
    - `401 Unauthorized` - The user is not authenticated

##### Customer Account API Endpoints

**Root:** `/api/users/c`

- `POST /` - Creates a new customer account.
  - **Request body** (`UserCreate`): `{"email": str, "password": str, "confirm_password": str, "first_name": str, "last_name": str}`
  - **Responses:**
    - `201 Created` - Returns the created `Customer` object.
    - `409 Conflict` - A customer with the given email already exists.
    - `422 Unprocessable Entity` - The request body is invalid or missing required fields

- `PATCH /{user_id}` - Updates an existing customer account.
  - **Path parameter:** `user_id` (string)
  - **Request body** (`UserUpdate`): `{"email": str (optional), "password": str (optional), "confirm_password": str (optional), "first_name": str (optional), "last_name": str (optional), active: bool (optional)}`
  - **Responses:**
    - `200 OK` - Returns the updated `Customer` object.
    - `400 Bad Request` - The user is inactive
    - `401 Unauthorized` - The user is not authenticated
    - `403 Forbidden` - The user does not have permission to update the account (is not the account owner or an admin)
    - `404 Not Found` - The customer with the given ID does not exist.
    - `409 Conflict` - A customer with the given email already exists.
    - `422 Unprocessable Entity` - The request body is invalid or missing required fields

- `POST /{user_id}` - Adds a new address to an existing customer account.
  - **Path parameter:** `user_id` (string)
  - **Request body** (`CustomerAddress`): `{"label": str, "address_line_1": str, "address_line_2": str (optional), "city": str, "province": str (capitalized two character province code), "postal code": str (capitalized postal code in the format A1A 1A1)}`
  - **Responses:**
    - `201 Created` - Returns the updated `Customer` object with the new address.
    - `400 Bad Request` - The user is inactive
    - `401 Unauthorized` - The user is not authenticated
    - `403 Forbidden` - The user does not have permission to add an address (is not the account owner or an admin)
    - `404 Not Found` - The customer with the given ID does not exist.
    - `409 Conflict` - An address with the given label already exists for the customer.
    - `422 Unprocessable Entity` - The request body is invalid or missing required fields

- `PATCH /{user_id}/{address_label}` - Updates an existing address for a customer account.
  - **Path parameters:** `user_id` (string), `address_label` (string)
  - **Request body** (`CustomerAddress`): `{"label": str, "address_line_1": str, "address_line_2": str (optional), "city": str, "province": str (capitalized two character province code), "postal code": str (capitalized postal code in the format A1A 1A1)}`
  - **Responses:**
    - `200 OK` - Returns the updated `Customer` object with the updated address.
    - `400 Bad Request` - The user is inactive
    - `401 Unauthorized` - The user is not authenticated
    - `403 Forbidden` - The user does not have permission to update the address (is not the account owner or an admin)
    - `404 Not Found` - The customer with the given ID or the address with the given label does not exist.
    - `422 Unprocessable Entity` - The request body is invalid or missing required fields

##### Restaurant Owner Account API Endpoints

**Root:** `/api/users/r`

- `POST /` - Creates a new restaurant owner account.
  - **Request body** (`UserCreate`): `{"email": str, "password": str, "confirm_password": str, "first_name": str, "last_name": str}`
  - **Responses:**
    - `201 Created` - Returns the created `RestaurantOwner` object.
    - `409 Conflict` - A restaurant owner with the given email already exists.
    - `422 Unprocessable Entity` - The request body is invalid or missing required fields

- `PATCH /{user_id}` - Updates an existing restaurant owner account.
  - **Path parameter:** `user_id` (string)
  - **Request body** (`RestaurantOwnerUpdate`): `{"email": str (optional), "password": str (optional), "confirm_password": str (optional), "first_name": str (optional), "last_name": str (optional), active: bool (optional), "restaurant_id": str (optional)}`
  - **Responses:**
    - `200 OK` - Returns the updated `RestaurantOwner` object.
    - `400 Bad Request` - The user is inactive
    - `401 Unauthorized` - The user is not authenticated
    - `403 Forbidden` - The user does not have permission to update the account (is not the account owner or an admin)
    - `404 Not Found` - The restaurant owner with the given ID does not exist.
    - `409 Conflict` - A restaurant owner with the given email already exists.
    - `422 Unprocessable Entity` - The request body is invalid or missing required fields

#### Driver account API Endpoints
**Root:** `/api/users/d`

- `POST /` - Create a new driver account
  - **Request body** (`UserCreate`): `{"email": str, "password": str, "confirm_password": str, "first_name": str, "last_name": str}`
  - **Responses:**
    - `201 Created` - Returns the created `Driver` object.
    - `409 Conflict` - A driver with the given email already exists.
    - `422 Unprocessable Entity` - The request body is invalid or missing required fields

- `PATCH /{driver_id}` - Updates an existing driver account
  - **Path parameter:** `driver_id` 
  - **Request body** (`UserUpdate`): `{"email": str (optional), "password": str (optional), "confirm_password": str (optional), "first_name": str (optional), "last_name": str (optional), active: bool (optional)}`
  - **Responses:**
    - `200 OK` - Returns the updated `Driver` object.
    - `400 Bad Request` - The user is inactive
    - `401 Unauthorized` - The user is not authenticated
    - `403 Forbidden` - The user does not have permission to update the account (is not the driver or an admin)
    - `404 Not Found` - The driver with the given ID does not exist.
    - `409 Conflict` - A driver with the given email already exists.
    - `422 Unprocessable Entity` - The request body is invalid or missing required fields

#### Cart API Endpoints

**Root:** `/api/carts`

- `POST /` - Creates a new cart for a customer with its first menu item.
  - **Request body** (`CartCreate`): `{ "customer_id": str, "menu_item_id": str, "quantity": int (optional, default 1, must be > 0) }`
  - **Responses:**
    - `201 Created` - Returns the created `Cart` (`id` = customer id, `restaurant_id`, `items`, `subtotal`)
    - `400 Bad Request` - The user is inactive
    - `401 Unauthorized` - The user is not authenticated
    - `403 Forbidden` - The user does not have permission to create a cart (is not a customer)
    - `404 Not Found` - The menu item does not exist
    - `409 Conflict` - The customer already has an active cart
    - `422 Unprocessable Entity` - Invalid request body, or the menu item (or its restaurant) is not active
- `DELETE /{customer_id}` - Deletes the customer's active cart from `data/carts.json`.
  - **Path parameter:** `customer_id` (string)
  - **Request body:** None
  - **Responses:**
    - `204 No Content` - The cart was deleted (no response body)
    - `400 Bad Request` - The user is inactive
    - `401 Unauthorized` - The user is not authenticated
    - `403 Forbidden` - The user does not have permission to delete the cart (is not the account owner or an admin)
    - `404 Not Found` - The customer does not have an active cart

- `GET /{customer_id}` - Retrieves the customer's active cart, with the restaurant name, each menu item's name, quantity and price, the total quantity, and the subtotal.
  - **Path parameter:** `customer_id` (string)
  - **Request body:** None
  - **Responses:**
    - `200 OK` - Returns a `CartResponse`
    - `400 Bad Request` - The user is inactive
    - `401 Unauthorized` - The user is not authenticated
    - `403 Forbidden` - The user does not have permission to view the cart (is not the cart owner or an admin)
    - `404 Not Found` - The customer does not have an active cart

- `POST /me` - Adds a menu item to the customer's cart, or increases its quantity if it is already in the cart.
  - **Path parameter:** `customer_id` (string)
  - **Request body** (`CartItemAdd`): `{ "menu_item_id": str, "quantity": int (optional, default 1, must be > 0) }`
  - **Responses:**
    - `200 OK` - Returns the updated `Cart` (`id` = customer id, `restaurant_id`, `items`, `subtotal`)
    - `400 Bad Request` - The user is inactive
    - `401 Unauthorized` - The user is not authenticated
    - `403 Forbidden` - The user does not have permission to add to the cart (is not the cart owner)
    - `404 Not Found` - The customer does not have an active cart, or the menu item does not exist
    - `422 Unprocessable Entity` - Invalid request body, the menu item is unavailable, or the menu item belongs to a different restaurant than the cart

- `PATCH /me/items/{menu_item_id}` - Sets the quantity of an item already in the customer's cart and recalculates the subtotal.
  - **Path parameter:** `menu_item_id` (string)
  - **Request body** (`CartItemUpdate`): `{ "quantity": int (must be > 0) }`
  - **Responses:**
    - `200 OK` - Returns the updated `Cart`
    - `400 Bad Request` - The user is inactive
    - `401 Unauthorized` - The user is not authenticated
    - `403 Forbidden` - The user is not a customer
    - `404 Not Found` - The customer has no active cart, or the item is not in the cart
    - `422 Unprocessable Entity` - The quantity is missing or less than 1

- `DELETE /me/items/{menu_item_id}` - Removes an item from the customer's cart. Removing the last item deletes the cart.
  - **Path parameter:** `menu_item_id` (string)
  - **Responses:**
    - `204 No Content` - The item was removed
    - `400 Bad Request` - The user is inactive
    - `401 Unauthorized` - The user is not authenticated
    - `403 Forbidden` - The user is not a customer
    - `404 Not Found` - The customer has no active cart, or the item is not in the cart

#### Order API Endpoints

**Root:** `/api/orders`

- `POST /` - Checks out a customer's cart: creates an order using the current menu item prices, saves it with its items, and deletes the cart.
  - **Query parameter (optional):** `address_label` (string) - which saved address to deliver to. Without it, the customer's first saved address is used. The customer must have at least one saved address.
  - **Request body** (`OrderCreate`): `{ "customer_id": str }`
  - **Responses:**
    - `201 Created` - Returns the created `Order` (`id`, `customer_id`, `restaurant_id`, `order_date`, `status` = `pending`, `total`, `restaurant_name`, `delivery_address`). The restaurant name, menu item names, prices and the customer's first saved address are saved as a snapshot at checkout, so later changes do not affect the order.
    - `400 Bad Request` - The user is inactive
    - `401 Unauthorized` - The user is not authenticated
    - `403 Forbidden` - The user does not have permission to create an order (is not a customer)
    - `404 Not Found` - The customer does not exist, is not an active customer, has no active cart, has no saved address, or has no address with the given label
    - `409 Conflict` - A cart item belongs to a different restaurant than the cart
    - `422 Unprocessable Entity` - Invalid request body, the cart is empty, or the restaurant or a menu item is missing or inactive

- `PATCH /{order_id}/status` - Moves an order to its next status. Allowed transitions: `pending` → `confirmed` or `cancelled`; `confirmed` → `preparing` or `cancelled`; `preparing` → `ready`. `ready` → `picked up` and `picked up` → `delivered` only happen through the order's delivery. `delivered` and `cancelled` are final.
  - **Path parameter:** `order_id` (string)
  - **Request body** (`OrderStatusUpdate`): `{ "status": str }`, one of `pending`, `confirmed`, `preparing`, `ready`, `picked up`, `delivered`, `cancelled`
  - **Responses:**
    - `200 OK` - Returns the updated `Order` (`id`, `customer_id`, `restaurant_id`, `order_date`, `status`, `total`)
    - `400 Bad Request` - The user is inactive
    - `401 Unauthorized` - The user is not authenticated
    - `403 Forbidden` - The user does not have permission to update the order status (is not the restaurant owner or an admin)
    - `404 Not Found` - The order does not exist
    - `409 Conflict` - The transition is not allowed from the order's current status (the order is unchanged)
    - `422 Unprocessable Entity` - The status is not an allowed value, or the request body is malformed

- `POST /{order_id}/cancel` - Cancels an order. Customers can cancel their own orders, restaurant owners their restaurant's orders, and admins any order.
  - **Path parameter:** `order_id` (string)
  - **Request body:** None
  - **Responses:**
    - `200 OK` - Returns the cancelled `Order`
    - `400 Bad Request` - The user is inactive
    - `401 Unauthorized` - The user is not authenticated
    - `403 Forbidden` - The user does not own the order (or its restaurant)
    - `404 Not Found` - The order does not exist
    - `409 Conflict` - The order is not `pending` or `confirmed` (the order is unchanged)

- `GET /` - Lists orders with their customer name, restaurant name, and items. Filters are optional and can be combined; with none, all orders are returned.
  - **Query parameters (optional):** `customer_id` (string), `restaurant_id` (string), `status` (one of `pending`, `confirmed`, `preparing`, `ready`, `picked up`, `delivered`, `cancelled`)
  - **Request body:** None
  - **Responses:**
    - `200 OK` - Returns a list of `OrderResponse` (an empty list if no orders match)
    - `400 Bad Request` - The user is inactive
    - `401 Unauthorized` - The user is not authenticated
    - `403 Forbidden` - The user does not have permission to view the orders in the query (is not the customer, restaurant owner, or an admin)
    - `422 Unprocessable Entity` - A query parameter or status value is invalid

- `GET /{order_id}` - Retrieves an order with its customer name, restaurant name, and items.
  - **Path parameter:** `order_id` (string)
  - **Request body:** None
  - **Responses:**
    - `200 OK` - Returns an `OrderResponse` (`order_id`, `customer_name`, `restaurant_name`, `order_date`, `status`, `total`, `items`, `delivery_address`). Names and address come from the checkout snapshot.
    - `400 Bad Request` - The user is inactive
    - `401 Unauthorized` - The user is not authenticated
    - `403 Forbidden` - The user does not have permission to view the order (is not the customer, restaurant owner, or an admin)
    - `404 Not Found` - The order does not exist

#### Delivery API Endpoints

**Root:** `/api/deliveries`

- `POST /`: Creates an unassigned delivery for a ready order. Restaurant owners can create deliveries for their own restaurant's orders, and admins for any order.
  - **Request body** (`DeliveryCreate`): `{ "order_id": str }`
  - **Responses:**
    - `201 Created` - Returns the created `Delivery` (`id`, `order_id`, `driver_id`, `status` = `unassigned`, `start_time`, `end_time`)
    - `400 Bad Request` - The user is inactive
    - `401 Unauthorized` - The user is not authenticated
    - `403 Forbidden` - The user is not a restaurant owner or admin, or the order is not from the owner's restaurant
    - `404 Not Found` - The order does not exist
    - `409 Conflict` - The order is not ready, or it already has an active delivery
    - `422 Unprocessable Entity` - 	Pydantic validation error

- `PATCH /{delivery_id}/driver` - Assigns an existing, active driver to a delivery and returns the updated delivery.
  - **Request body** (`DeliverUpdateDriver`): `{"driver_id: str}`
    - **Responses:**
    - `200 OK` - Returns when driver assigned
    - `400 Bad Request` - The user is inactive
    - `401 Unauthorized` - The user is not authenticated
    - `403 Forbidden` - The user does not have permission to assign a driver
    - `404 Not Found` - The delivery does not exist, or the driver does not exist, is inactive, or is not a driver
    - `409 Conflict` - The delivery is already picked up or delivered
    - `422 Unprocessable Content` - Pydantic validation error

- `PATCH /{delivery_id}/status` - Moves a delivery to its next status and moves its order with it. Allowed transitions: assigned → picked up (the order goes ready → picked up) and picked up → delivered (the order goes picked up → delivered). A driver is assigned through the driver endpoint, not here. delivered is final.
  - **Request body** (`DeliverUpdateStatus`): `{"status: str}`
    - **Responses:**
    - `200 OK` - Returns when driver assigned
    - `400 Bad Request` - The user is inactive
    - `401 Unauthorized` - The user is not authenticated
    - `403 Forbidden` - The user does not have permission to update the delivery
    - `404 Not Found` - The delivery or its order does not exist
    - `409 Conflict` - The delivery cannot make that move, has no driver, or its order cannot move to the matching status; nothing is changed
    - `422 Unprocessable Content` - The status is invalid or the request is malformed

- `GET /{delivery_id}` - Lists orders with their customer name, restaurant name, and items. Filters are optional and can be combined; with none, all orders are returned.
  - **Query parameters:** `delivery_id`
  - **Request body:** `delivery_id`
  - **Responses:**
    - `200 OK` - Returns a list of `OrderResponse` (an empty list if no orders match)
    - `400 Bad Request` - The user is inactive
    - `401 Unauthorized` - The user is not authenticated
    - `403 Forbidden` - The user does not have permission to view the delivery
    - `404 Not Found` - The delivery does not exist
    - `422 Unprocessable Entity` -Validation Error

#### Report API Endpoints

**Root:** `/api/reports`

All report endpoints are read-only and only available to admins and restaurant owners. Admins see every restaurant; restaurant owners only see their own restaurant's orders (and nothing if they have no restaurant yet).

- `GET /order-status-counts` - Returns how many orders are in each status. Every status is included, with `0` if no orders have it.
  - **Request body:** None
  - **Responses:**
    - `200 OK` - Returns `{ status: count }` for all statuses (`pending`, `confirmed`, `preparing`, `ready`, `picked up`, `delivered`, `cancelled`)
    - `400 Bad Request` - The user is inactive
    - `401 Unauthorized` - The user is not authenticated
    - `403 Forbidden` - The user is not an admin or restaurant owner

- `GET /revenue-by-restaurant` - Returns the total revenue per restaurant, counting only `delivered` orders. Cancelled and unfinished orders are not counted.
  - **Request body:** None
  - **Responses:**
    - `200 OK` - Returns `{ restaurant_id: total }` (an empty object if there are no delivered orders)
    - `400 Bad Request` - The user is inactive
    - `401 Unauthorized` - The user is not authenticated
    - `403 Forbidden` - The user is not an admin or restaurant owner

- `GET /top-menu-items` - Returns menu items ranked by total quantity ordered, excluding cancelled orders. Ties are sorted by menu item id.
  - **Query parameter (optional):** `limit` (integer, at least 1, default `5`)
  - **Request body:** None
  - **Responses:**
    - `200 OK` - Returns a list of `{ "menu_item_id": str, "quantity": int }` (an empty list if there are no orders)
    - `400 Bad Request` - The user is inactive
    - `401 Unauthorized` - The user is not authenticated
    - `403 Forbidden` - The user is not an admin or restaurant owner
    - `422 Unprocessable Entity` - `limit` is less than 1
    
## Representative Data

**Restaurants**: [Food-Delivery-project/data/restaurants.json](https://github.com/Harshlall92/Food-Delivery-project/blob/main/data/restaurants.json)

**Menu Items**: [Food-Delivery-project/data/menu_items.json](https://github.com/Harshlall92/Food-Delivery-project/blob/main/data/menu-items.json)

**Users**: [Food-Delivery-project/data/users.json](https://github.com/Harshlall92/Food-Delivery-project/blob/main/data/users.json)

**Carts**: [Food-Delivery-project/data/cart.json](https://github.com/Harshlall92/Food-Delivery-project/blob/main/data/cart.json)

**Order**: [Food-Delivery-project/data/order-item.json](https://github.com/Harshlall92/Food-Delivery-project/blob/main/data/order-item.json)
           [Food-Delivery-project/data/orders.json](https://github.com/Harshlall92/Food-Delivery-project/blob/main/data/orders.json)
**Delivery**: [Food-Delivery-project/data/delivery.json](https://github.com/Harshlall92/Food-Delivery-project/blob/main/data/delivery.json)
## Tests

Tests can be run with the following command in your terminal:

```bash
pytest -v
```
To test out different account, here are some login and different id 
- customer account: 
  - Email:test@example.com 
  - Password: password 
  - customer_id: 01a1e9a4-021a-7f27-8546-c524b7f1ae7b
- restaurant owner account: kinfolk
  - Email: owner@kinfolk.com
  - Password: password
  - restaurant_id: 01a0fd78-2c5c-72f4-b913-672a802a7116
- driver account:
  - Email: new@gmail.com
  - Password: newPw
  - driver_id: 01a24055-fef0-7fff-9d8a-01b02a0ce956
- admin account:
  - Email: admin@pilates.com
  - Password: password
- delivery_id: 01a242b3-49f9-7654-beb8-3babc3a97bf5
- order_id: 01a242b0-bb6a-7740-9907-6704ea367388

## Repository Structure

```
Food-Delivery-project/
├── .github
│   ├── ISSUE_TEMPLATE
│   │   ├── epic.md
│   │   ├── sub_task.md
│   │   ├── task.md
│   │   └── user_story.md
│   └── workflows
│   │   └── python-app.yml
│   └── pull_request_template.md
├── app/
│   ├── api/
│   │   └── routes/
│   ├── repositories/
│   ├── schemas/
│   ├── services/
│   └── main.py
├── data/
│   ├── restaurants.json
│   ├── menu-items.json
│   ├── orders.json
│   ├── order-item.json
│   ├── cart.json
│   ├── delivery.json
│   └── users.json
├── docs/
│   ├── scrum/
│   │   ├── team-agreement.md
│   │   ├── milestone1node.md
│   │   └── Team-Meeting-2026-10-26.md
│   ├── Software-Architecture.md
│   └── Software-Requirements-Specification.md
├── expF/
│   ├── react/
├── tests/
├── PROVENANCE.md
├── .gitignore
├── requirements.txt
└── README.md
```
