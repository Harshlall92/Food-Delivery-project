import { useState } from 'react';
import { Link } from 'react-router'
import { apiRequest, jsonRequest } from '../api/client.js'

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
        setError('')
        setMessage('')

        if (formData.password !== formData.confirm_password) {
            setError('Passwords do not match');
            return;
        }

        const endpointByType = {
            'Customer': 'c',
            'Restaurant Owner': 'r',
            'Driver': 'd',
        };
        const endpoint = '/api/users/' + endpointByType[formData.accountType];

        try {
            await apiRequest(endpoint, {
                auth: false,
                ...jsonRequest('POST', {
                    email: formData.email,
                    first_name: formData.first_name,
                    last_name: formData.last_name,
                    password: formData.password,
                    confirm_password: formData.confirm_password,
                }),
            });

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

                    <label>
                        <input
                            type="radio"
                            name="accountType"
                            value="Driver"
                            checked={formData.accountType === 'Driver'}
                            onChange={handleInputChange}
                        />
                        Driver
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
                <Link to="/login">Log in</Link>
            </p>
            {error && <p className="error-message" role="alert">{error}</p>}
            {message && <p className="success-message" role="status">{message}</p>}
        </div>
    );
}

export default RegisterPage;