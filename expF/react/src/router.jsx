import { createBrowserRouter } from "react-router"
import App from './App.jsx'
import LoginPage from './pages/LoginPage.jsx'
import RegisterPage from './pages/RegisterPage.jsx'
import ViewAccountPage from './pages/ViewAccountPage.jsx'

export const router = createBrowserRouter([
{
    path: "/",
    Component: App,
    children: [
        {path: "login", Component: LoginPage},
        {path: "register", Component: RegisterPage},
        {path: "account", Component: ViewAccountPage},
    ]
}
])