import { useState } from 'react';

function LoginPage() {
    const [formData, setFormData] = useState({
        email: '',
        password: ''
    });
    const [error, setError] = useState('');
    const [message, setMessage] = useState('');

    function handleInputChange(event) {
        const { name, value } = event.target;
        setFormData(currentData => ({ ...currentData, [name]: value }));
    }

    async function handleSubmit(event) {
        event.preventDefault();
        setError('');
        setMessage('');

        try {
            const response = await fetch('/api/token', {
                method: 'POST',
                headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
                body: new URLSearchParams(formData),
            });
            const responseData = await response.json();

            if (!response.ok) {
                throw new Error(responseData.detail || 'Unable to log in. Please check your email and password.');
            }

            if (!responseData.access_token) {
                throw new Error('The server did not return an access token.');
            }

            localStorage.setItem('access_token', responseData.access_token);
            setMessage('Logged in successfully.');
        } catch (submitError) {
            setError(submitError.message);
        }
    }

    return (
        <div>
            <h1>Log in to your Account</h1>
            <form onSubmit={handleSubmit}>
                <div>
                    <label htmlFor="username">Email:</label>
                    <input
                        id="username"
                        type="email"
                        name="username"
                        value={formData.username}
                        onChange={handleInputChange}
                        autoComplete="username"
                        required
                    />
                </div>

                <div>
                    <label htmlFor="password">Password:</label>
                    <input
                        id="password"
                        type="password"
                        name="password"
                        value={formData.password}
                        onChange={handleInputChange}
                        autoComplete="current-password"
                        required
                    />
                </div>

                <button type="submit">Log in</button>
            </form>

            <p>
                Don&apos;t have an account? <a href="/register">Create one</a>
            </p>
            {error && <p style={{ color: 'red' }}>{error}</p>}
            {message && <p style={{ color: 'green' }}>{message}</p>}
        </div>
    );
}

export default LoginPage