import { createBrowserRouter } from "react-router"
import App from './App.jsx'
import RegisterPage from './pages/RegisterPage.jsx'

export const router = createBrowserRouter([
{
    path: "/",
    Component: App,
    children: [
        {path: "register", Component: RegisterPage},
    ]
}
])