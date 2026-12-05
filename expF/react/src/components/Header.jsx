import { Link, useNavigate } from 'react-router'
import { useAuth } from '../auth/useAuth.js'

function Header() {
    const { user, logout, status } = useAuth()
    const navigate = useNavigate()

    function handleLogout() {
        logout()
        navigate('/login', { replace: true })
    }

    return (
        <header className="site-header">
            <Link className="brand" to="/">Pilates Princesses Food Delivery</Link>
            <nav aria-label="Main navigation">
                {user?.role === 'customer' && (
                    <>
                        <Link to="/restaurants">Restaurants</Link>
                        <Link to="/cart">Cart</Link>
                        <Link to="/orders">Orders</Link>
                        <Link to="/account">My account</Link>
                    </>
                )}
                {user?.role === 'restaurant_owner' && (
                    <>
                        <Link to="/owner">Restaurant dashboard</Link>
                        <Link to="/orders">Orders</Link>
                        <Link to="/deliveries">Deliveries</Link>
                        <Link to="/reports">Reports</Link>
                        <Link to="/account">My account</Link>
                    </>
                )}
                {user?.role === 'driver' && (
                    <>
                        <Link to="/deliveries">Deliveries</Link>
                        <Link to="/account">My account</Link>
                    </>
                )}
                {user?.role === 'admin' && (
                    <>
                        <Link to="/admin">Admin</Link>
                        <Link to="/deliveries">Deliveries</Link>
                        <Link to="/reports">Reports</Link>
                        <Link to="/account">My account</Link>
                    </>
                )}
                {status === 'unauthenticated' && (
                    <>
                        <Link to="/login">Log in</Link>
                        <Link to="/register">Create account</Link>
                    </>
                )}
                {user && (
                    <button className="link-button" type="button" onClick={handleLogout}>
                        Log out
                    </button>
                )}
            </nav>
        </header>
    )
}

export default Header
