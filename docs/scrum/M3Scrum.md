# Sprint Planning 3

## Sprint Information
- **Sprint / Milestone:** Milestone 3
- **Sprint dates:** 2026-11-21 to 2026-12-04
- **Planning meeting date:** Every Monday and Friday
- **Facilitator:** Harsh Lall, Adam Edamura
### Team Members
- [x] Harsh
- [x] Adam
- [x] Zuhaer
- [x] Likhitha
---
## 1. Sprint Goal
> What should the team have working by the end of this sprint?

**Sprint Goal:** Complete, integrate and stabilize the application so the full workflow runs end to end
(Customer → Restaurant/Menu → Cart → Checkout → Order → Delivery → Completion → Reports),
behind authentication, with a React frontend, and delivered as a Dockerized release.

[EPIC 04] Account creation and updatability
- [x] #80 TASK: Add authentication module (JWT, role-based access on every router)
- [x] `GET /api/users/me` endpoint for the current user
- [x] Tests
- [x] Documentation / API updates

[EPIC 05] Order Food
- [x] #81 US: Order lifecycle and cancellation
- [x] #82 US: Delivery management (#89 TASK 06-01: Prepare Backend for Deliveries)
- [x] #83 US: Reports (revenue, top items, order status counts)
- [x] #84 TASK: Save order snapshot at checkout
- [x] #85 TASK: Remove saved order if order items fail to save during checkout
- [x] #61 / #62 Remove item from cart and update cart item quantity
- [x] Tests
- [x] Documentation / API updates

Frontend
- [x] Migrate the frontend to React (router, header, login, registration, account page)
- [x] Restaurant, cart, checkout, order, delivery and report pages
- [x] Remove the old HTML frontend

Release
- [ ] #86 TASK: Dockerize frontend and backend for M3
- [ ] `m3-release` tag and Canvas deliverables
---
## 2. Sprint Backlog

| Issue / PR | Item | Owner | Status |
|---|---|---|---|
| #80 / PR #79 | Authentication module: OAuth2 + JWT, role checks on restaurants, menu items, users, carts and orders routers | Adam | Done |
| — | Test suite clean-up: shared builders, `auth_header` helper, repository fixtures | Adam | Done |
| — | React frontend: router, header, login, registration, account page, `/api/users/me` | Adam | Done |
| #85 / PR #87 | Checkout rollback: remove the saved order if order items fail to save; keep the cart | Likhitha | Done |
| #81 / PR #94 | Order lifecycle: transition rules, 409 for invalid transitions, cancel endpoint, access checks, tests | Zuhaer | Done |
| #83 / PR #88 | Reports: revenue by restaurant, top menu items, order status counts | Likhitha | Done |
| #82, #89 | Delivery management: delivery model/repository, create, assign driver, status updates synced with orders | Harsh, Adam | Done |
| #84 / PR #97 | Order snapshot at checkout: restaurant name, menu item names, delivery address | Likhitha | Done |
| — | Delivery and report pages, removal of old frontend, case-insensitive search, required delivery address at checkout | Harsh | Done |
| #61, #62 | Cart: update item quantity and remove items (backend + cart page) | Zuhaer | Done |
| — | Choose delivery address at checkout, save customer name on orders, account page endpoint fixes | Zuhaer | Done |
| — | Rebase `react/v0.1` onto main after PR #97 and resolve conflicts | Zuhaer | Done |
| — | Scope reports to the restaurant owner's restaurant on the server | Zuhaer | In progress |
| #64 | Safe persistence: atomic JSON writes, keep a backup of corrupt files | Zuhaer | In progress |
| — | End-to-end test: cart → checkout → delivery → reports | Zuhaer | In progress |
| — | README: run backend and frontend, demo accounts, updated endpoints | Team | In progress |
| #86 | Dockerize frontend and backend, `docker-compose.yml`, `docs/milestone3/` artefacts | Zuhaer, Team | To do |
| #75 | Run CI tests on feature branches | Team | To do |
---
## 3. Sprint Review
### Completed
- Every router requires authentication, and roles are checked for customer, restaurant owner, driver and admin operations.
- Orders move only through valid states (pending → confirmed → preparing → ready → picked up → delivered, with cancellation from pending or confirmed). Invalid transitions return 409.
- "Ready → picked up" and "picked up → delivered" happen only through the delivery workflow, which keeps order and delivery state consistent.
- Checkout validates the customer, delivery address, cart, restaurant and menu items before writing, recalculates prices, saves the order before clearing the cart, and removes the order if its items fail to save.
- Orders keep a snapshot (customer name, restaurant name, menu item names, prices, delivery address) so later changes do not rewrite past orders.
- Reports are read-only, count only delivered orders for revenue, exclude cancelled orders from top items, and return zeros or empty results for empty data. Ties are sorted by menu item id.
- Customers can change item quantities and remove items from their cart.
- The React frontend covers the full workflow for each role.

### Remaining before release
- Dockerized release (#86) and the `m3-release` tag.
- Server-side report scoping for restaurant owners, atomic file writes and the end-to-end test.
- Move scrum notes to `scrum/` and provenance to `docs/PROVENANCE.md`.
- Close completed issues still open on the board (#57–#62, #70–#73, #81, #82).
---
## 4. Dependencies and Integration
Work was tracked through GitHub issues, with parent user stories and their tasks linked on the "Delivery App" project board.

- **Authentication (#80)** had to merge first: order lifecycle, delivery and reports all check roles.
- **Order lifecycle (#81)** came before **Delivery (#82)**: delivery creation requires a `ready` order, and the delivery service moves the order to `picked up` and `delivered`.
- **Reports (#83)** depend on order statuses from #81 and #82 (revenue counts delivered orders only).
- **Order snapshot (#84)** and the address-selection work changed the same checkout code, so they were integrated by rebasing `react/v0.1` onto main after PR #97.
- **React frontend** depends on the `/api` routes and the `/api/token` login endpoint.
- **Docker (#86)** depends on all other work being merged.

### Integration Plan
Each issue is developed on its own branch and merged to `main` through a pull request with at least one review. The React frontend was developed on `react/v0.1` and kept up to date by rebasing onto `main`. After each merge the full pytest suite is run to catch integration problems early.
---
## 5. Risks and Potential Blockers
- **Docker is pass/fail.** If the Teaching Team cannot run the images, the whole milestone gets 0. Mitigation: test the images and compose file on a clean machine before submitting.
- **Parallel changes to the same files** (checkout and order snapshot). Mitigation: rebase often and run the full suite after resolving conflicts.
- **JSON persistence has no transactions.** A failure part way through a write could corrupt data. Mitigation: validate before writing, roll back the order if its items fail to save, and write files atomically.
- **Shared branch history.** Rebasing `react/v0.1` requires a force push, so teammates must re-sync. Mitigation: announce rebases and use `--force-with-lease`.
- **Tight deadline** at the end of the term, and illness, as in previous sprints. Teammates pick up each other's tasks when needed.
---
## 6. Definition of Done
For work to be considered **DONE**, the team agrees that it must
satisfy the following:
- [ ] Requirements/acceptance criteria are satisfied.
- [ ] Business logic is implemented in the appropriate service
layer.
- [ ] Persistence is handled through the repository layer.
- [ ] Appropriate unit tests are included.
- [ ] Appropriate integration/API tests are included.
- [ ] Tests pass.
- [ ] Code has been reviewed by at least one teammate.
- [ ] Review feedback has been addressed.
- [ ] Documentation has been updated where necessary.
- [ ] The change is integrated into the team's working version.
- [ ] No known critical defects remain.
---
## 7. Sprint Commitment
Before ending the meeting, each team member should confirm their
understanding of the sprint plan.
| Team Member | Initial Responsibilities | Confirmed |
|---|---|---|
| Adam | Authentication module (#80), test suite clean-up, React frontend setup and account pages, delivery feature support | ✅ |
| Harsh | Delivery management (#82, #89), delivery and report pages, frontend clean-up, Docker support | ✅ |
| Likhitha | M3 user stories, checkout rollback (#85), reports (#83), order snapshot (#84) | ✅ |
| Zuhaer | Order lifecycle and cancellation (#81), cart quantity/removal, checkout address selection, report scoping and persistence fixes, Dockerization (#86) | ✅ |
---
## Meeting Notes
- **Order statuses:** `pending`, `confirmed`, `preparing`, `ready`, `picked up`, `delivered`, `cancelled`. `delivered` and `cancelled` are final. Transition rules live in one place in the order service, not in the routes.
- **Delivery statuses:** `unassigned` → `assigned` → `picked up` → `delivered`. One active delivery per order, and a driver must be assigned before pickup.
- **Snapshots:** the order stores the customer name, restaurant name and delivery address. Each order item stores the menu item name and price. Older orders without these fields fall back to current names.
- **Delivery address:** checkout requires at least one saved address. The customer can pick which address to use on the cart page (first address by default).
- **Reports:** revenue counts delivered orders only, top items exclude cancelled orders, and ties are sorted by menu item id. Admins see all restaurants, restaurant owners only their own.
- **Frontend:** moved from server-rendered HTML pages to React (Vite) in `expF/react`. The old frontend was removed.
- **Release:** backend and frontend images, `docker-compose.yml`, demo data and demo accounts for every role go in `docs/milestone3/`. Tag the assessed commit as `m3-release`.