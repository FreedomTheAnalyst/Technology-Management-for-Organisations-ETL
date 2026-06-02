import csv
import json
import xml.etree.ElementTree as ET
from pathlib import Path
import re
from datetime import date, datetime
from pony.orm import Database, Required, Optional, db_session

# Database setup
db = Database()

class Customer(db.Entity):
    customer_type = Required(str)
    first_name = Optional(str)
    last_name = Optional(str)
    company_name = Optional(str)
    phone_number = Optional(str)
    email_address = Optional(str)
    payment_method = Optional(str)
    street_address = Optional(str)
    city = Optional(str)
    postcode = Optional(str)
    card_number = Optional(str)
    expiry_date = Optional(str)
    cvv = Optional(str)
    dob = Optional(date)
    sex = Optional(str)
    subscription_type = Optional(str)

class Employee(db.Entity):
    employee_id = Required(int, unique=True)
    first_name = Optional(str)
    last_name = Optional(str)
    role = Optional(str)
    department = Optional(str)
    age = Optional(int)
    retired = Optional(bool, default=False)
    dependants = Optional(int)
    marital_status = Optional(str)
    salary = Optional(float)
    pension = Optional(float, default=0.0)
    commute_distance = Optional(float)
    vehicle_registration = Optional(str)
    vehicle_make = Optional(str)
    vehicle_model = Optional(str)
    vehicle_year = Optional(int)
    flagged_prompts = Optional(str)

# Data normalization functions
def clean_phone_number(phone):
    # Remove all non-digit characters
    phone = re.sub(r'[^\d]', '', phone or '')

    # Handle UK-specific formatting rules
    if phone.startswith('44') and not phone.startswith('440'):
        phone = '+44' + phone[2:]
    elif phone.startswith('0'):
        phone = '+44' + phone[1:]
    elif phone.startswith('440'):
        phone = '+44' + phone[3:]
    elif not phone.startswith('+44'):
        phone = '+44' + phone.lstrip('0')

    # Validate the length of the phone number
    if len(phone) == 13:  # +44 followed by 10 digits
        return phone
    else:
        print(f"Invalid phone number: {phone}")
        return None

def normalize_date(date_str):
    if isinstance(date_str, date):
        return date_str  
    if not isinstance(date_str, str) or not date_str.strip().strip():
        return None  
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(date_str, fmt).date()
        except ValueError:
            continue
    print(f"Unrecognized date format: {date_str}")  
    return None


def extract_customers(file_path):
    with open(file_path, 'r', encoding='utf-8') as file:
        reader = csv.DictReader(file)
        for row in reader:
            row['phone_number'] = clean_phone_number(row['phone_number'])
            yield row
    
def extract_employees(file_path):
    with open(file_path, 'r', encoding='utf-8') as file:
        reader = csv.DictReader(file)
        employees = []
        for row in reader:
            row['dob'] = normalize_date(row.get('dob'))
            employees.append(row)
        return employees
    
def extract_subscriptions(file_path):    
    with open(file_path, 'r', encoding='utf-8') as file:
        return json.load(file)

def extract_vehicles(file_path):
    vehicles = []
    tree = ET.parse(file_path)
    root = tree.getroot()
    for employee in root.findall('Employee'):
        vehicle_info = employee.find('VehicleInfo')
        vehicle_data = {
            "first_name": employee.get('FirstName', '').strip(),
            "last_name": employee.get('LastName', '').strip(),
            "department": employee.get('Department', '').strip(),
            "age": int(employee.get('Age', 0)),
            "vehicle_registration": vehicle_info.find('Registration').text.strip() if vehicle_info is not None and vehicle_info.find('Registration') is not None else '',
            'vehicle_make': vehicle_info.find('Make').text.strip() if vehicle_info is not None and vehicle_info.find('Make') is not None else '',
            'vehicle_model': vehicle_info.find('Model').text.strip() if vehicle_info is not None and vehicle_info.find('Model') is not None else '',
            'vehicle_year': int(vehicle_info.find('Year').text) if vehicle_info is not None and vehicle_info.find('Year') is not None else None,
        }
        vehicles.append(vehicle_data)
    return vehicles

def extract_salaries(file_path):
    with open(file_path, 'r', encoding='utf-8') as file:
        return json.load(file)
    
def extract_billing(file_path):
    customers = [] 
    tree = ET.parse(file_path)
    root = tree.getroot()
    for customer in root.findall('Customer'):
        phone_number = customer.findtext('PhoneNo', '').strip()
        customer_data = {
            "first_name": customer.findtext('FirstName', '').strip(),
            "last_name": customer.findtext('LastName', '').strip(),
            "company_name": customer.findtext('CompanyName', '').strip(),
            "phone_number": clean_phone_number(phone_number),
            "payment_method": customer.findtext('PaymentMethod', '').strip(),
            "billing_address": {
                "street": customer.find('BillingAddress/Street').text.strip() if customer.find('BillingAddress/Street') is not None else '',
                "city": customer.find('BillingAddress/City').text.strip() if customer.find('BillingAddress/City') is not None and customer.find('BillingAddress/City').text is not None else '',
                "postcode": customer.find('BillingAddress/Postcode').text.strip() if customer.find('BillingAddress/Postcode') is not None else '',
            },
            "card_details": {
                "card_number": customer.find('CardDetails/CardNumber').text.strip() if customer.find('CardDetails/CardNumber') is not None else '',
                "expiry_date": customer.find('CardDetails/ExpiryDate').text.strip() if customer.find('CardDetails/ExpiryDate') is not None else '',
                "cvv": customer.find('CardDetails/CVV').text.strip() if customer.find('CardDetails/CVV') is not None and customer.find('CardDetails/CVV').text is not None else '',
            } if customer.find('CardDetails') is not None else {}
        }
        customers.append(customer_data)
    return customers

def flagged_prompts(file_path):
    with open(file_path, 'r', encoding='utf-8') as file:
        return [line.strip() for line in file]
    

def transform_customers(customers_data, customers_billing_data, customers_subscriptions_data):
    unified_customers = []

    for customer in customers_data:
        customer["source"] = customer.get("customer_type", "CSV")
        unified_customers.append({
            "customer_type": customer["source"],
            "first_name": customer.get("first_name"),
            "last_name": customer.get("last_name"),
            "company_name": customer.get("company_name"),
            "phone_number": customer.get("phone_number") or 'N/A',
            "email_address": customer.get("email"),
            "payment_method": None,
            "street_address": None,
            "city": None,
            "postcode": None,
            "card_number": "",
            "expiry_date": "",
            "cvv": "",
            "dob": normalize_date(customer.get("dob")),
            "sex": customer.get("sex"),
            "subscription_type": None
        })

    for customer in customers_billing_data:
        for unified_customer in unified_customers:
            if unified_customer.get("first_name") == customer.get("first_name") and unified_customer.get("last_name") == customer.get("last_name"):
                unified_customer.update({
                    "payment_method": customer.get("payment_method"),
                    "street_address": customer.get("billing_address", {}).get("street"),
                    "city": customer.get("billing_address", {}).get("city"),
                    "postcode": customer.get("billing_address", {}).get("postcode"),
                    "card_number": customer.get("card_details", {}).get("card_number", ""),
                    "expiry_date": customer.get("card_details", {}).get("expiry_date", ""),
                    "cvv": customer.get("card_details", {}).get("cvv", "")
                })

    for customer in customers_subscriptions_data:
        for unified_customer in unified_customers:
            if unified_customer["first_name"] == customer.get("first_name") and unified_customer["last_name"] == customer.get("last_name"):
                unified_customer["subscription_type"] = customer.get("subscription_type")

    return unified_customers

def transform_employees(employees_data, employees_vehicles_data, employees_salaries_data, flagged_prompts_data):
    unified_employees = []
    
    for employee in employees_data:
        unified_employees.append({
            "employee_id": int(employee.get("employee_id")),
            "first_name": employee.get("first_name"),
            "last_name": employee.get("last_name"),
            "role": employee.get("role"),
            "department": employee.get("department"),
            "age": int(employee.get("age", 0)),
            "retired": employee.get("retired", "False").lower() == "true",
            "dependants": int(employee.get("dependants", 0)) if employee.get("dependants", "0").isdigit() else 0,
            "marital_status": employee.get("marital_status"),
            "salary": float(employee.get("salary", 0.0)),
            "pension": float(employee.get("pension", 0.0)),
            "commute_distance": float(employee.get("commute_distance", 0.0)),
            "vehicle_registration": employee.get("vehicle_registration") or '',
            "vehicle_make": employee.get("vehicle_make", ''),
            "vehicle_model": employee.get("vehicle_model", ''),
            "vehicle_year": int(employee.get("vehicle_year")) if employee.get("vehicle_year") else None,
            "flagged_prompts": ", ".join([prompt for prompt in flagged_prompts_data if str(employee.get("employee_id")) in prompt])
        })
        
    for vehicle in employees_vehicles_data:
        for emp in unified_employees:
            if emp.get("first_name") == vehicle.get("first_name") and emp.get("last_name") == vehicle.get("last_name"):
                emp["vehicle_registration"] = vehicle.get("vehicle_registration")
                emp["vehicle_make"] = vehicle.get("vehicle_make")
                emp["vehicle_model"] = vehicle.get("vehicle_model")
                emp["vehicle_year"] = int(vehicle.get("vehicle_year")) if vehicle.get("vehicle_year") else None
    
    for salary in employees_salaries_data:
        for emp in unified_employees:
            if emp.get("employee_id") == salary.get("employee_id"):
                emp["salary"] = float(salary.get("salary", 0.0) or 0.0)
                emp["pension"] = float(salary.get("pension", 0.0) or 0.0)
                emp["commute_distance"] = float(salary.get("commute_distance", 0.0) or 0.0)
    
    return unified_employees

data_dir = Path('raw-data')
file_paths = {
    'customers_csv': data_dir / 'customers.csv',
    'employees_csv': data_dir / 'employees.csv',
    'customers_billing': data_dir / 'customers_billing.xml',
    'employees_vehicles': data_dir / 'employees_vehicles.xml',
    'customers_subscriptions': data_dir / 'customers_subscriptions.json',
    'employees_salaries': data_dir / 'employees_salaries.json',
    'flagged_prompts': data_dir / 'flagged_prompts.txt'
}

customers_data = extract_customers(file_paths['customers_csv'])
employees_data = extract_employees(file_paths['employees_csv'])
flagged_prompts_data = flagged_prompts(file_paths['flagged_prompts'])
customers_billing_data = extract_billing(file_paths['customers_billing'])
employees_vehicles_data = extract_vehicles(file_paths['employees_vehicles'])


customers_subscriptions_data = extract_subscriptions(file_paths['customers_subscriptions'])
employees_salaries_data = extract_salaries(file_paths['employees_salaries'])

UnifiedCustomers = transform_customers(customers_data, customers_billing_data, customers_subscriptions_data)
UnifiedEmployees = transform_employees(employees_data, employees_vehicles_data, employees_salaries_data, flagged_prompts_data)

# Connect to the database
db.bind(provider='mysql', host='europa.ashley.work', user='student_bi86xq', password='iE93F2@8EhM@1zhD&u9M@K', db='student_bi86xq')

# Generate the database tables
db.generate_mapping(create_tables=True)

# Insert the data into the database
def insert_Customers(customers):
    with db_session:
        for customer in customers:
            try:
                Customer(**customer)
            except Exception as e:
                print(f"Error inserting customer: {customer}, Error: {e}")
        db.commit()

def insert_Employees(employees):
    with db_session:
        for employee in employees:
            try:
                Employee(**employee)
            except Exception as e:
                print(f"Error inserting employee: {employee['first_name']} {employee['last_name']}, Error: {e}")
        db.commit()

insert_Customers(UnifiedCustomers)
insert_Employees(UnifiedEmployees)

# print("Unified Customers:", UnifiedCustomers)
# print("Unified Employees:", UnifiedEmployees)

print("Data insertion completed successfully.")
