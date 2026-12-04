import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router';

function ViewAccountPage() {
    const [account, setAccount] = useState(null);
    const [error, setError] = useState('');
    const [isLoading, setIsLoading] = useState(true);
    const navigate = useNavigate();

    useEffect(() => {
        const accessToken = localStorage.getItem('access_token');
        if (!accessToken) {
            navigate('/login', { replace: true });
            return;
        }

        let isMounted = true;

        async function loadAccount() {
            try {
                const response = await fetch('/api/users/me', {
                    headers: { Authorization: `Bearer ${accessToken}` },
                });
                const responseData = await response.json();

                if (response.status === 401) {
                    localStorage.removeItem('access_token');
                    navigate('/login', { replace: true });
                    return;
                }

                if (!response.ok) {
                    throw new Error(responseData.detail || 'Unable to load account information.');
                }

                if (isMounted) {
                    setAccount(responseData);
                }
            } catch (loadError) {
                if (isMounted) {
                    setError(loadError.message);
                }
            } finally {
                if (isMounted) {
                    setIsLoading(false);
                }
            }
        }

        loadAccount();

        return () => {
            isMounted = false;
        };
    }, [navigate]);

    if (isLoading) {
        return <p>Loading account information...</p>;
    }

    if (error) {
        return <p role="alert" style={{ color: 'red' }}>{error}</p>;
    }

    if (!account) {
        return null;
    }

    const roleLabels = {
        customer: 'Customer',
        restaurant_owner: 'Restaurant Owner',
        admin: 'Administrator',
    };

    function handleLogout() {
        localStorage.removeItem('access_token');
        navigate('/login', { replace: true });
    }

    return (
        <section>
            <h1>My Account</h1>
            <dl>
                <dt>First name</dt>
                <dd>{account.first_name}</dd>

                <dt>Last name</dt>
                <dd>{account.last_name}</dd>

                <dt>Email</dt>
                <dd>{account.email}</dd>

                <dt>Account type</dt>
                <dd>{roleLabels[account.role] || 'User'}</dd>

                <dt>Status</dt>
                <dd>{account.active ? 'Active' : 'Inactive'}</dd>
            </dl>

            <button type="button" onClick={handleLogout}>Log out</button>

            {account.role === 'customer' && (
                <section>
                    <h2>Saved addresses</h2>
                    {account.addresses?.length > 0 ? (
                        <ul>
                            {account.addresses.map((address, index) => (
                                <li key={`${address.label}-${index}`}>
                                    <h3>{address.label}</h3>
                                    <address>
                                        {address.address_line_1}
                                        {address.address_line_2 && <>, {address.address_line_2}</>}
                                        <br />
                                        {address.city}, {address.province} {address.postal_code}
                                        <br />
                                        {address.country}
                                    </address>
                                </li>
                            ))}
                        </ul>
                    ) : (
                        <p>No saved addresses.</p>
                    )}
                </section>
            )}
        </section>
    );
}

export default ViewAccountPage;