import pytest
from fastapi import status
from fastapi.testclient import TestClient
from app.main import app
from app.schemas.common import CanadianProvinceCode
from tests.services.test_authentication import PASSWORD
from tests.util.builders import create_test_admin, create_test_customer, create_test_customer_address, create_user_with_role, create_test_restaurant_owner
from tests.util.fixtures import mocked_user_repository, mocked_restaurant_repository
from tests.util.helpers import add_user_to_repository, token_for

client = TestClient(app)

def create_user_payload(*,
        email = "test@example.com",
        password = PASSWORD,
        confirm_password = PASSWORD,
        first_name = "Test",
        last_name = "User",
        ) -> dict:
    return {
        "email": email,
        "password": password,
        "confirm_password": confirm_password,
        "first_name": first_name,
        "last_name": last_name,
    }

class TestCustomerRoutes:

    @staticmethod
    def address_payload(*, 
        label: str = "Home", address_line_1: str = "123 Main St", address_line_2: str | None = None,
        city: str ="Testville", province: CanadianProvinceCode = "BC", postal_code: str = "A1A 1A1"
    ):
        return create_test_customer_address(
            label=label,
            address_line_1=address_line_1,
            address_line_2=address_line_2,
            city=city,
            province=province,
            postal_code=postal_code
        ).model_dump()

    class TestCreateCustomerEndpoint:

        endpoint = "/api/users/c"

        def test_create_customer_account(self, mocked_user_repository):
            payload = create_user_payload()

            response = client.post(self.endpoint, json=payload)

            assert response.status_code == status.HTTP_201_CREATED
            assert response.json()["email"] == payload["email"]

        def test_rejects_duplicate_email(self, mocked_user_repository):
            payload = create_user_payload()

            client.post(self.endpoint, json=payload)

            response = client.post(self.endpoint, json=payload)

            assert response.status_code == status.HTTP_409_CONFLICT
            assert response.json()["detail"] == f"User with email {payload['email']} already exists."

        def test_rejects_mismatched_passwords(self, mocked_user_repository):
            payload = create_user_payload(confirm_password="differentpw")

            response = client.post(self.endpoint, json=payload)

            assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
            assert "Passwords do not match" in response.json()["detail"][0]["msg"]

        @pytest.mark.parametrize(
            "required_field", 
            ["email", "password", "confirm_password", "first_name", "last_name"]
        )
        def test_rejects_missing_fields(self, required_field, mocked_user_repository):
            payload = create_user_payload()
            del payload[required_field]

            response = client.post(self.endpoint, json=payload)

            assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

    class TestUpdateCustomerEndpoint:

        def parametrize_endpoint(self, customer_id):
            return f"/api/users/c/{customer_id}"

        def update_customer_payload(self, **kwargs):
            payload = {}
            for field in ["email", "password", "confirm_password", "first_name", "last_name", "active"]:
                if field in kwargs:
                    payload[field] = kwargs[field]
            return payload

        @pytest.mark.parametrize(
            "authorization_header",
            ["", "Bearer invalid_token"]
        )
        def test_requires_authentication(self, authorization_header):
            response = client.patch(
                self.parametrize_endpoint("some-customer-id"),
                headers={"Authorization": authorization_header},
                json=self.update_customer_payload(email="test@example.com")
            )

            assert response.status_code == status.HTTP_401_UNAUTHORIZED

        def test_allows_customer_to_update_thier_account(self, mocked_user_repository):
            user = create_test_customer()
            add_user_to_repository(user)
            token = token_for(user)
            
            payload = self.update_customer_payload(
                email="other@example.com",
                password="newpassword",
                confirm_password="newpassword",
                first_name="Tim",
                last_name="Apple",
                active=False
            )

            response = client.patch(
                self.parametrize_endpoint(user.id),
                headers={"Authorization": f"Bearer {token}"},
                json=payload
            )

            assert response.status_code == status.HTTP_200_OK
            assert response.json()["email"] == payload["email"]

        def test_allows_admin_to_update_customer_account(self, mocked_user_repository):
            customer = create_test_customer()
            add_user_to_repository(customer)
            admin = create_test_admin()
            add_user_to_repository(admin)

            token = token_for(admin)

            payload = self.update_customer_payload(
                email="updated@email.com",
                active=False
            )

            response = client.patch(
                self.parametrize_endpoint(customer.id),
                headers={"Authorization": f"Bearer {token}"},
                json=payload
            )

            assert response.status_code == status.HTTP_200_OK
            assert response.json()["email"] == payload["email"]

        def test_rejects_update_by_wrong_customer(self, mocked_user_repository):
            customer1 = create_test_customer(email="customer1@example.com")
            add_user_to_repository(customer1)
            customer2 = create_test_customer(email="customer2@example.com")
            add_user_to_repository(customer2)

            token = token_for(customer1)

            payload = self.update_customer_payload(
                email="updated@email.com"
            )

            response = client.patch(
                self.parametrize_endpoint(customer2.id),
                headers={"Authorization": f"Bearer {token}"},
                json=payload
            )

            assert response.status_code == status.HTTP_403_FORBIDDEN
            assert response.json()["detail"] == "You do not have permission to update this customer account"

        def test_rejects_inactive_user(self, mocked_user_repository):
            customer = create_test_customer(active=False)
            add_user_to_repository(customer)

            token = token_for(customer)

            payload = self.update_customer_payload(
                email="updated@email.com"
            )

            response = client.patch(
                self.parametrize_endpoint(customer.id),
                headers={"Authorization": f"Bearer {token}"},
                json=payload
            )

            assert response.status_code == status.HTTP_400_BAD_REQUEST

        def test_rejects_incorrect_role(self, mocked_user_repository):
            restaurant_owner = create_test_restaurant_owner()
            add_user_to_repository(restaurant_owner)

            token = token_for(restaurant_owner)

            payload = self.update_customer_payload(
                email="updated@email.com"
            )

            response = client.patch(
                self.parametrize_endpoint("some-customer-id"),
                headers={"Authorization": f"Bearer {token}"},
                json=payload
            )

            assert response.status_code == status.HTTP_403_FORBIDDEN

        def test_raises_error_for_nonexistent_customer(self, mocked_user_repository):
            admin = create_test_admin()
            add_user_to_repository(admin)

            token = token_for(admin)

            payload = self.update_customer_payload(
                email="updated@email.com"
            )

            response = client.patch(
                self.parametrize_endpoint("nonexistent-customer-id"),
                headers={"Authorization": f"Bearer {token}"},
                json=payload
            )

            assert response.status_code == status.HTTP_404_NOT_FOUND

        def test_rejects_update_with_duplicate_email(self, mocked_user_repository):
            customer1 = create_test_customer(email="existing@example.com")
            add_user_to_repository(customer1)
            customer2 = create_test_customer()
            add_user_to_repository(customer2)

            token = token_for(customer2)

            payload = self.update_customer_payload(
                email="existing@example.com"
            )

            response = client.patch(
                self.parametrize_endpoint(customer2.id),
                headers={"Authorization": f"Bearer {token}"},
                json=payload
            )

            assert response.status_code == status.HTTP_409_CONFLICT
            assert response.json()["detail"] == f"User with email {payload['email']} already exists."

        @pytest.mark.parametrize(
            "invalid_payload",
            [
                {"password": "newpassword", "confirm_password": "differentpassword"},
                {"password": "newpassword"},
                {"email": "invalid-email-format"},
                {"first_name": ""},
                {"last_name": ""},
            ]
        )
        def test_rejects_invalid_update_payload(self, invalid_payload, mocked_user_repository):
            customer = create_test_customer()
            add_user_to_repository(customer)

            token = token_for(customer)

            response = client.patch(
                self.parametrize_endpoint(customer.id),
                headers={"Authorization": f"Bearer {token}"},
                json=invalid_payload
            )

            assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

        @pytest.mark.parametrize(
            "role",
            ["restaurant_owner", "admin"]
        )
        def test_rejects_update_for_wrong_role(self, role, mocked_user_repository):
            user = create_user_with_role(role)
            add_user_to_repository(user)    

            admin = create_test_admin(email="admin@example.com")
            add_user_to_repository(admin)
            token = token_for(admin)

            payload = self.update_customer_payload(
                email="updated@email.com"
            )

            response = client.patch(
                self.parametrize_endpoint(user.id),
                headers={"Authorization": f"Bearer {token}"},
                json=payload
            )

            assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

    class TestAddCustomerAddressEndpoint:

        def parametrize_endpoint(self, customer_id):
            return f"/api/users/c/{customer_id}"

        @pytest.mark.parametrize(
            "authorization_header",
            ["", "Bearer invalid_token"]
        )
        def test_requires_authentication(self, authorization_header):
            response = client.post(
                self.parametrize_endpoint("some-customer-id"),
                headers={"Authorization": authorization_header},
                json=TestCustomerRoutes.address_payload()
            )

            assert response.status_code == status.HTTP_401_UNAUTHORIZED

        def test_allows_correct_customer_and_adds_address(self, mocked_user_repository):
            user = create_test_customer()
            add_user_to_repository(user)
            token = token_for(user)

            payload = TestCustomerRoutes.address_payload()

            response = client.post(
                self.parametrize_endpoint(user.id),
                headers={"Authorization": f"Bearer {token}"},
                json=payload
            )

            assert response.status_code == status.HTTP_201_CREATED
            assert any(addr["label"] == payload["label"] for addr in response.json()["addresses"])

        def test_allows_admin_to_add_address_for_customer(self, mocked_user_repository):
            customer = create_test_customer()
            add_user_to_repository(customer)
            admin = create_test_admin()
            add_user_to_repository(admin)

            token = token_for(admin)

            payload = TestCustomerRoutes.address_payload()

            response = client.post(
                self.parametrize_endpoint(customer.id),
                headers={"Authorization": f"Bearer {token}"},
                json=payload
            )

            assert response.status_code == status.HTTP_201_CREATED
            assert any(addr["label"] == payload["label"] for addr in response.json()["addresses"])

        def test_rejects_inactive_user(self, mocked_user_repository):
            customer = create_test_customer(active=False)
            add_user_to_repository(customer)

            token = token_for(customer)

            payload = TestCustomerRoutes.address_payload()

            response = client.post(
                self.parametrize_endpoint(customer.id),
                headers={"Authorization": f"Bearer {token}"},
                json=payload
            )

            assert response.status_code == status.HTTP_400_BAD_REQUEST

        def test_rejects_request_by_wrong_role(self, mocked_user_repository):
            restaurant_owner = create_test_restaurant_owner()
            add_user_to_repository(restaurant_owner)

            token = token_for(restaurant_owner)

            payload = TestCustomerRoutes.address_payload()

            response = client.post(
                self.parametrize_endpoint("some-customer-id"),
                headers={"Authorization": f"Bearer {token}"},
                json=payload
            )

            assert response.status_code == status.HTTP_403_FORBIDDEN



        def test_add_address_to_nonexistent_customer(self, mocked_user_repository):
            admin = create_test_admin()
            add_user_to_repository(admin)
            token = token_for(admin)

            response = client.post(
                self.parametrize_endpoint("nonexistent-id"),
                headers={"Authorization": f"Bearer {token}"},
                json=TestCustomerRoutes.address_payload()
            )

            assert response.status_code == status.HTTP_404_NOT_FOUND
            assert response.json()["detail"] == "User with id nonexistent-id not found."

        def test_add_duplicate_address_label_to_customer(self, mocked_user_repository):
            customer = create_test_customer(
                addresses=[create_test_customer_address(label="Home")]
            )
            add_user_to_repository(customer)
            token = token_for(customer)

            payload = TestCustomerRoutes.address_payload()

            response = client.post(
                self.parametrize_endpoint(customer.id),
                headers={"Authorization": f"Bearer {token}"},
                json=payload
            )

            assert response.status_code == status.HTTP_409_CONFLICT
            assert response.json()["detail"] == f"Address with label {payload['label']} already exists for this customer."

        def test_rejects_addition_to_non_customer(self, mocked_user_repository):
            restaurant_owner = create_test_restaurant_owner()
            add_user_to_repository(restaurant_owner)
            admin = create_test_admin()
            add_user_to_repository(admin)
            token = token_for(admin)

            response = client.post(
                self.parametrize_endpoint(restaurant_owner.id),
                headers={"Authorization": f"Bearer {token}"},
                json=TestCustomerRoutes.address_payload()
            )

            assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
            assert f"User with id {restaurant_owner.id} is not a customer." in response.json()["detail"]

        @pytest.mark.parametrize(
            "missing_field",
            ["address_line_1", "city", "province", "postal_code"]
        )
        def test_rejects_missing_required_fields(self,missing_field, mocked_user_repository):
            customer = create_test_customer()
            add_user_to_repository(customer)
            token = token_for(customer)

            payload = TestCustomerRoutes.address_payload()
            del payload[missing_field]

            response = client.post(
                self.parametrize_endpoint(customer.id),
                headers={"Authorization": f"Bearer {token}"},
                json=payload
            )

            assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

        def test_rejects_invalid_province_code(self, mocked_user_repository):
            customer = create_test_customer()
            add_user_to_repository(customer)
            token = token_for(customer)

            payload = TestCustomerRoutes.address_payload()
            payload["province"] = "INVALID"

            response = client.post(
                self.parametrize_endpoint(customer.id),
                headers={"Authorization": f"Bearer {token}"},
                json=payload
            )

            assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

        @pytest.mark.parametrize(
            "invalid_postal_code",
            ["123", "A1A1A1", "A1A-1A1", "123 456"]
        )
        def test_rejects_invalid_postal_code_format(self, invalid_postal_code, mocked_user_repository):
            customer = create_test_customer()
            add_user_to_repository(customer)
            token = token_for(customer)

            payload = TestCustomerRoutes.address_payload()
            payload["postal_code"] = invalid_postal_code

            response = client.post(
                self.parametrize_endpoint(customer.id),
                headers={"Authorization": f"Bearer {token}"},
                json=payload
            )

            assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

    class TestUpdateCustomerAddressEndpoint:

        def parametrize_endpoint(self, customer_id, address_label):
            return f"/api/users/c/{customer_id}/{address_label}"

        def customer_with_address(self, address_label="Home"):
            customer = create_test_customer(
                addresses=[create_test_customer_address(label=address_label)]
            )
            add_user_to_repository(customer)
            return customer

        @pytest.mark.parametrize(
            "authorization_header",
            ["", "Bearer invalid_token"]
        )
        def test_requires_authentication(self, authorization_header):
            response = client.patch(
                self.parametrize_endpoint("customer-id", "Label"),
                headers={"Authorization": authorization_header},
                json=TestCustomerRoutes.address_payload(label="Work")
            )

            assert response.status_code == status.HTTP_401_UNAUTHORIZED

        def test_allows_customer_to_update_their_address(self, mocked_user_repository):
            customer = self.customer_with_address(address_label="Home")
            token = token_for(customer)

            updated_address_payload = TestCustomerRoutes.address_payload(
                label="Home",
                address_line_1="456 Elm St",
                city="Newville",
                province="ON",
                postal_code="B2B 2B2"
            )

            response = client.patch(
                self.parametrize_endpoint(customer.id, "Home"),
                headers={"Authorization": f"Bearer {token}"},
                json=updated_address_payload
            )

            assert response.status_code == status.HTTP_200_OK
            assert any(addr["address_line_1"] == updated_address_payload["address_line_1"] for addr in response.json()["addresses"])

        def test_allows_admin_to_update_customer_address(self, mocked_user_repository):
            customer = self.customer_with_address(address_label="Home")
            admin = create_test_admin()
            add_user_to_repository(admin)
            token = token_for(admin)

            updated_address_payload = TestCustomerRoutes.address_payload(
                label="Home",
                address_line_1="456 Elm St",
                city="Newville",
                province="ON",
                postal_code="B2B 2B2"
            )

            response = client.patch(
                self.parametrize_endpoint(customer.id, "Home"),
                headers={"Authorization": f"Bearer {token}"},
                json=updated_address_payload
            )

            assert response.status_code == status.HTTP_200_OK
            assert any(addr["address_line_1"] == updated_address_payload["address_line_1"] for addr in response.json()["addresses"])

        def test_rejects_update_by_wrong_customer(self, mocked_user_repository):
            customer1 = self.customer_with_address(address_label="Home")
            customer2 = self.customer_with_address(address_label="Home")
            token = token_for(customer1)

            updated_address_payload = TestCustomerRoutes.address_payload(
                label="Home",
                address_line_1="456 Elm St",
                city="Newville",
                province="ON",
                postal_code="B2B 2B2"
            )

            response = client.patch(
                self.parametrize_endpoint(customer2.id, "Home"),
                headers={"Authorization": f"Bearer {token}"},
                json=updated_address_payload
            )

            assert response.status_code == status.HTTP_403_FORBIDDEN
            assert response.json()["detail"] == "You do not have permission to update this address for this customer"

        def test_rejects_inactive_user(self, mocked_user_repository):
            customer = create_test_customer(active=False, addresses=[create_test_customer_address(label="Home")])
            add_user_to_repository(customer)
            token = token_for(customer)

            updated_address_payload = TestCustomerRoutes.address_payload(
                label="Home",
                address_line_1="456 Elm St",
                city="Newville",
                province="ON",
                postal_code="B2B 2B2"
            )

            response = client.patch(
                self.parametrize_endpoint(customer.id, "Home"),
                headers={"Authorization": f"Bearer {token}"},
                json=updated_address_payload
            )

            assert response.status_code == status.HTTP_400_BAD_REQUEST

        def test_rejects_request_by_wrong_role(self, mocked_user_repository):
            restaurant_owner = create_test_restaurant_owner()
            add_user_to_repository(restaurant_owner)
            token = token_for(restaurant_owner)

            updated_address_payload = TestCustomerRoutes.address_payload(
                label="Home",
                address_line_1="456 Elm St",
                city="Newville",
                province="ON",
                postal_code="B2B 2B2"
            )

            response = client.patch(
                self.parametrize_endpoint("some-customer-id", "Home"),
                headers={"Authorization": f"Bearer {token}"},
                json=updated_address_payload
            )

            assert response.status_code == status.HTTP_403_FORBIDDEN

        def test_rejects_update_for_nonexistent_customer(self, mocked_user_repository):
            admin = create_test_admin()
            add_user_to_repository(admin)
            token = token_for(admin)

            updated_address_payload = TestCustomerRoutes.address_payload(
                label="Home",
                address_line_1="456 Elm St",
                city="Newville",
                province="ON",
                postal_code="B2B 2B2"
            )

            response = client.patch(
                self.parametrize_endpoint("nonexistent-customer-id", "Home"),
                headers={"Authorization": f"Bearer {token}"},
                json=updated_address_payload
            )

            assert response.status_code == status.HTTP_404_NOT_FOUND

        def test_rejects_update_for_nonexistent_address_label(self, mocked_user_repository):
            customer = self.customer_with_address(address_label="Home")
            token = token_for(customer)

            updated_address_payload = TestCustomerRoutes.address_payload(
                label="Work",
                address_line_1="456 Elm St",
                city="Newville",
                province="ON",
                postal_code="B2B 2B2"
            )

            response = client.patch(
                self.parametrize_endpoint(customer.id, "NonexistentLabel"),
                headers={"Authorization": f"Bearer {token}"},
                json=updated_address_payload
            )

            assert response.status_code == status.HTTP_404_NOT_FOUND
            assert response.json()["detail"] == f"Address with label NonexistentLabel not found for this customer."       

        @pytest.mark.parametrize(
            "missing_field",
            ["address_line_1", "city", "province", "postal_code"]
        )
        def test_rejects_update_with_invalid_payload(self, missing_field, mocked_user_repository):
            customer = self.customer_with_address(address_label="Home")
            token = token_for(customer)

            updated_address_payload = TestCustomerRoutes.address_payload(
                label="Home",
                address_line_1="456 Elm St",
                city="Newville",
                province="ON",
                postal_code="B2B 2B2"
            )
            del updated_address_payload[missing_field]

            response = client.patch(
                self.parametrize_endpoint(customer.id, "Home"),
                headers={"Authorization": f"Bearer {token}"},
                json=updated_address_payload
            )

            assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

        def test_rejects_update_to_non_customer(self, mocked_user_repository):
            admin = create_test_admin()
            add_user_to_repository(admin)
            token = token_for(admin)

            updated_address_payload = TestCustomerRoutes.address_payload(
                label="Home",
                address_line_1="456 Elm St",
                city="Newville",
                province="ON",
                postal_code="B2B 2B2"
            )

            response = client.patch(
                self.parametrize_endpoint(admin.id, "Home"),
                headers={"Authorization": f"Bearer {token}"},
                json=updated_address_payload
            )

            assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
            assert f"User with id {admin.id} is not a customer." in response.json()["detail"]

class TestRestaurantOwnerRoutes:

    class TestCreateRestaurantOwnerEndpoint:

        endpoint = "/api/users/r"

        def test_create_restaurant_owner_account(self, mocked_user_repository):
            payload = create_user_payload()

            response = client.post(self.endpoint, json=payload)

            assert response.status_code == status.HTTP_201_CREATED
            assert response.json()["email"] == payload["email"]

        def test_create_restaurant_owner_account_duplicate_email(self, mocked_user_repository):
            owner = create_test_restaurant_owner(email="test@example.com")
            add_user_to_repository(owner)

            payload = create_user_payload(email="test@example.com")

            response = client.post(self.endpoint, json=payload)

            assert response.status_code == status.HTTP_409_CONFLICT
            assert response.json()["detail"] == f"User with email {payload['email']} already exists."

        @pytest.mark.parametrize(
            "missing_field",
            ["email", "password", "confirm_password", "first_name", "last_name"]
        )
        def test_rejects_missing_payload_fields(self, missing_field, mocked_user_repository):
            payload = create_user_payload()
            del payload[missing_field]

            response = client.post(self.endpoint, json=payload)

            assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

        def test_rejects_mismatched_passwords(self, mocked_user_repository):
            payload = create_user_payload(confirm_password="differentpw")

            response = client.post(self.endpoint, json=payload)

            assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
            assert "Passwords do not match" in response.json()["detail"][0]["msg"] 
            
    class TestUpdateRestaurantOwnerEndpoint:

        def parametrize_endpoint(self, owner_id):
            return f"/api/users/r/{owner_id}"
        
        def update_restaurant_owner_payload(self, *,
            email: str | None = None, password: str | None = None, confirm_password: str | None = None,
            first_name: str | None = None, last_name: str | None = None, restaurant_id: str | None = None
        ):
            return {
                "email": email,
                "password": password,
                "confirm_password": confirm_password,
                "first_name": first_name,
                "last_name": last_name,
                "restaurant_id": restaurant_id
            }

        @pytest.mark.parametrize(
            "authorization_header",
            ["", "Bearer invalid_token"]
        )
        def test_requires_authentication(self, authorization_header):
            response = client.patch(
                self.parametrize_endpoint("some-owner-id"),
                headers={"Authorization": authorization_header},
                json=self.update_restaurant_owner_payload()
            )
            assert response.status_code == status.HTTP_401_UNAUTHORIZED

        def test_allows_restaurant_owner_to_update_their_account(self, mocked_user_repository):
            owner = create_test_restaurant_owner()
            add_user_to_repository(owner)
            token = token_for(owner)

            response = client.patch(
                self.parametrize_endpoint(owner.id),
                headers={"Authorization": f"Bearer {token}"},
                json=self.update_restaurant_owner_payload(email="newemail@example.com")
            )

            assert response.status_code == status.HTTP_200_OK
            assert response.json()["email"] == "newemail@example.com"

        def test_allows_admin_to_update_restaurant_owner_account(self, mocked_user_repository):
            owner = create_test_restaurant_owner()
            add_user_to_repository(owner)
            admin = create_test_admin()
            add_user_to_repository(admin)
            token = token_for(admin)

            response = client.patch(
                self.parametrize_endpoint(owner.id),
                headers={"Authorization": f"Bearer {token}"},
                json=self.update_restaurant_owner_payload(email="newemail@example.com")
            )

            assert response.status_code == status.HTTP_200_OK
            assert response.json()["email"] == "newemail@example.com"

        def test_rejects_update_by_wrong_restaurant_owner(self, mocked_user_repository):
            owner1 = create_test_restaurant_owner(email="owner1@example.com")
            owner2 = create_test_restaurant_owner(email="owner2@example.com")
            add_user_to_repository(owner1)
            add_user_to_repository(owner2)
            token = token_for(owner2)

            response = client.patch(
                self.parametrize_endpoint(owner1.id),
                headers={"Authorization": f"Bearer {token}"},
                json=self.update_restaurant_owner_payload(email="newemail@example.com")
            )

            assert response.status_code == status.HTTP_403_FORBIDDEN
            assert response.json()["detail"] == "You do not have permission to update this account"

        def test_rejects_inactive_user(self, mocked_user_repository):
            owner = create_test_restaurant_owner(active=False)
            add_user_to_repository(owner)
            token = token_for(owner)

            response = client.patch(
                self.parametrize_endpoint(owner.id),
                headers={"Authorization": f"Bearer {token}"},
                json=self.update_restaurant_owner_payload(email="newemail@example.com")
            )

            assert response.status_code == status.HTTP_400_BAD_REQUEST

        def test_rejects_request_by_wrong_role(self, mocked_user_repository):
            customer = create_test_customer()
            add_user_to_repository(customer)
            token = token_for(customer)

            response = client.patch(
                self.parametrize_endpoint("some-owner-id"),
                headers={"Authorization": f"Bearer {token}"},
                json=self.update_restaurant_owner_payload()
            )

            assert response.status_code == status.HTTP_403_FORBIDDEN

        def test_raises_error_for_nonexistent_restaurant_owner(self, mocked_user_repository):
            admin = create_test_admin()
            add_user_to_repository(admin)
            token = token_for(admin)

            response = client.patch(
                self.parametrize_endpoint("nonexistent-owner-id"),
                headers={"Authorization": f"Bearer {token}"},
                json=self.update_restaurant_owner_payload()
            )

            assert response.status_code == status.HTTP_404_NOT_FOUND

        def test_raises_error_for_nonexistent_restaurant(self, mocked_user_repository):
            owner = create_test_restaurant_owner()
            add_user_to_repository(owner)
            token = token_for(owner)

            response = client.patch(
                self.parametrize_endpoint(owner.id),
                headers={"Authorization": f"Bearer {token}"},
                json=self.update_restaurant_owner_payload(restaurant_id="nonexistent-restaurant-id")
            )

            assert response.status_code == status.HTTP_404_NOT_FOUND
            assert response.json()["detail"] == "Restaurant with id nonexistent-restaurant-id not found."

        def test_rejects_update_with_duplicate_email(self, mocked_user_repository):
            owner1 = create_test_restaurant_owner(email="owner1@example.com")
            owner2 = create_test_restaurant_owner(email="owner2@example.com")
            add_user_to_repository(owner1)
            add_user_to_repository(owner2)
            token = token_for(owner2)

            response = client.patch(
                self.parametrize_endpoint(owner2.id),
                headers={"Authorization": f"Bearer {token}"},
                json=self.update_restaurant_owner_payload(email="owner1@example.com")
            )

            assert response.status_code == status.HTTP_409_CONFLICT
            assert response.json()["detail"] == f"User with email {owner1.email} already exists."

        @pytest.mark.parametrize(
            "invalid_payload",
            [
                {"password": "newpassword", "confirm_password": "differentpassword"},
                {"password": "newpassword"},
                {"email": "invalid-email-format"},
                {"first_name": ""},
                {"last_name": ""},
            ]
        )
        def test_rejects_invalid_payload(self,invalid_payload, mocked_user_repository):
            owner = create_test_restaurant_owner()
            add_user_to_repository(owner)
            token = token_for(owner)

            response = client.patch(
                self.parametrize_endpoint(owner.id),
                headers={"Authorization": f"Bearer {token}"},
                json=invalid_payload
            )

            assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

        @pytest.mark.parametrize(
            "role",
            ["customer", "admin"]
        )
        def test_rejects_update_for_wrong_role(self, role, mocked_user_repository):
            user = create_user_with_role(role)
            add_user_to_repository(user)    

            admin = create_test_admin(email="admin@example.com")
            add_user_to_repository(admin)
            token = token_for(admin)

            response = client.patch(
                self.parametrize_endpoint(user.id),
                headers={"Authorization": f"Bearer {token}"},
                json=self.update_restaurant_owner_payload(email="newemail@example.com")
            )

            assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
