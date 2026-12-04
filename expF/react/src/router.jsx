import { createBrowserRouter } from 'react-router'
import App from './App.jsx'
import LoginPage from './pages/LoginPage.jsx'
import RegisterPage from './pages/RegisterPage.jsx'
import ViewAccountPage from './pages/ViewAccountPage.jsx'
import RequireAuth from './components/RequireAuth.jsx'
import RestaurantListPage from './pages/RestaurantListPage.jsx'
import RestaurantDetailPage from './pages/RestaurantDetailPage.jsx'
import CartPage from './pages/CartPage.jsx'
import OrdersPage from './pages/OrdersPage.jsx'
import OrderDetailPage from './pages/OrderDetailPage.jsx'
import OwnerDashboardPage from './pages/OwnerDashboardPage.jsx'
import AdminDashboardPage from './pages/AdminDashboardPage.jsx'
import DeliveriesPage from './pages/DeliveriesPage.jsx'
import ReportsPage from './pages/ReportsPage.jsx'
import IndexRedirect from './components/IndexRedirect.jsx'

export const router = createBrowserRouter([
    {
        path: '/',
        element: <App />,
        children: [
            { index: true, element: <IndexRedirect /> },
            { path: 'login', element: <LoginPage /> },
            { path: 'register', element: <RegisterPage /> },
            {
                element: <RequireAuth />,
                children: [
                    { path: 'account', element: <ViewAccountPage /> },
                    {
                        element: <RequireAuth allowedRoles={['customer', 'admin']} />,
                        children: [
                            { path: 'restaurants', element: <RestaurantListPage /> },
                            { path: 'restaurants/:restaurantId', element: <RestaurantDetailPage /> },
                        ],
                    },
                    {
                        element: <RequireAuth allowedRoles={['customer']} />,
                        children: [
                            { path: 'cart', element: <CartPage /> },
                        ],
                    },
                    {
                        element: <RequireAuth allowedRoles={['customer', 'restaurant_owner', 'admin']} />,
                        children: [
                            { path: 'orders/:orderId', element: <OrderDetailPage /> },
                            { path: 'orders', element: <OrdersPage /> },
                        ],
                    },
                    {
                        element: <RequireAuth allowedRoles={['restaurant_owner']} />,
                        children: [
                            { path: 'owner', element: <OwnerDashboardPage /> },
                        ],
                    },
                    {
                        element: <RequireAuth allowedRoles={['admin']} />,
                        children: [
                            { path: 'admin', element: <AdminDashboardPage /> },
                        ],
                    },
                    {
                        element: <RequireAuth allowedRoles={['restaurant_owner', 'driver', 'admin']} />,
                        children: [
                            { path: 'deliveries', element: <DeliveriesPage /> },
                        ],
                    },
                    {
                        element: <RequireAuth allowedRoles={['restaurant_owner', 'admin']} />,
                        children: [
                            { path: 'reports', element: <ReportsPage /> },
                        ],
                    },
                ],
            },
            { path: '*', element: <p role="status">Page not found.</p> },
        ],
    },
])