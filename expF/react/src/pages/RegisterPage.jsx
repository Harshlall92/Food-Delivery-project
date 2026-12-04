import { useState } from 'react';

function RegisterPage() {
    const [formData, setFormData] = useState({
        accountType: 'Customer',
        email: '',
        first_name: '',
        last_name: '',
        password: '',
        confirm_password: '',
    });

    const [error, setError] = useState('');
    const [message, setMessage] = useState('');

    function handleInputChange(event) {
        const { name, value } = event.target;
        setFormData(currentData => ({ ...currentData, [name]: value }));
    }

    async function handleSubmit(event) {
        event.preventDefault(); // Prevent browser from refreshing the page on form submission

        if (formData.password !== formData.confirm_password) {
            setError('Passwords do not match');
            return;
        }

        const endpoint = '/api/users/' + (formData.accountType === 'Customer' ? 'c' : 'r');

        try {
            const response = await fetch(endpoint, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    email: formData.email,
                    first_name: formData.first_name,
                    last_name: formData.last_name,
                    password: formData.password,
                    confirm_password: formData.confirm_password,
                }),
            });

            if (!response.ok) {
                throw new Error('Account could not be created. Please check your input and try again.');
            }

            setMessage('Account created successfully! You can now log in.');

        } catch (error) {
            setError(error.message);
        }
    }

    return (
        <div>
            <h1>Create a new Account</h1>
            <form onSubmit={handleSubmit}>
                <fieldset>
                    <legend>Account Type</legend>

                    <label>
                        <input 
                            type="radio"
                            name="accountType"
                            value="Customer" 
                            checked={formData.accountType === 'Customer'} 
                            onChange={handleInputChange}
                        />
                        Customer
                    </label>

                    <label>
                        <input
                            type="radio"
                            name="accountType"
                            value="Restaurant Owner"
                            checked={formData.accountType === 'Restaurant Owner'}
                            onChange={handleInputChange}
                        />
                        Restaurant Owner
                    </label>
                </fieldset>

                {/* Personal Information Fields */}

                <div>
                    <label htmlFor="first_name">
                        First Name:
                    </label>
                    <input 
                        type="text"
                        name="first_name"
                        value={formData.first_name}
                        onChange={handleInputChange}
                        autoComplete="given-name"
                        required
                    />
                </div>

                <div>
                    <label htmlFor="last_name">
                        Last Name:
                    </label>
                    <input
                        type="text"
                        name="last_name"
                        value={formData.last_name}
                        onChange={handleInputChange}
                        autoComplete="family-name"
                        required
                    />
                </div>

                <div>
                    <label htmlFor="email">
                        Email:
                    </label>
                    <input
                        type="email"
                        name="email"
                        value={formData.email}
                        onChange={handleInputChange}
                        required
                    />
                </div>

                {/* Credentials */}

                <div>
                    <label htmlFor="password">
                        Password:
                    </label>
                    <input
                        type="password"
                        name="password"
                        value={formData.password}
                        onChange={handleInputChange}
                        autoComplete="new-password"
                        required
                    />
                </div>

                <div>
                    <label htmlFor="confirm_password">
                        Confirm Password:
                    </label>
                    <input
                        type="password"
                        name="confirm_password"
                        value={formData.confirm_password}
                        onChange={handleInputChange}
                        autoComplete="new-password"
                        required
                    />
                </div>

                <button type="submit">Create Account</button>
            </form>

            <p>
                Already have an account?{" "}
                <a href="/login">Log in</a>
            </p>
            {error && <p style={{ color: 'red' }}>{error}</p>}
            {message && <p style={{ color: 'green' }}>{message}</p>}
        </div>
    );
}

export default RegisterPage;