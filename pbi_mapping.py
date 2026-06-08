import os
import io
import logging
import pandas as pd
import psycopg2
import psycopg2.pool
import psycopg2.extras
import requests
import msal
from dotenv import load_dotenv

# Setup basic logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# --- CONFIGURATION ---
load_dotenv()
PG_HOST = os.getenv("PG_HOST")
PG_PORT = os.getenv("PG_PORT", "5432")
PG_DB = os.getenv("PG_DB")
PG_USER = os.getenv("PG_USER")
PG_PASSWORD = os.getenv("PG_PASSWORD")

CLIENT_ID = os.getenv("AZURE_CLIENT_ID")
CLIENT_SECRET = os.getenv("AZURE_CLIENT_SECRET")
TENANT_ID = os.getenv("AZURE_TENANT_ID")
SITE_ID = os.getenv("SHAREPOINT_SITE_ID")
OUTPUT_FILENAME = "final_transformed_data.csv"

# Column Mapping Dictionary
RENAME_DICT = {
        'epos_code': 'ePOS Code',
    'company_code': 'Company Code',
    'date_entry': 'Date',
    'acra_registered_name': 'ACRA REGISTERED NAME',
    'brand_name': 'Brand/Deal Name/Business Name',
    'sub_domain_link': 'Sub Domain Link (If Lead is already available in Backend) Fill only when EPOS client',
    'telesales_mr_internal': 'Tele Sales or MR (For KPI - Internal)',
    'market_researcher_name': 'Name of the Market Researcher',
    'original_source_marketing': 'Original Source (Marketing)',
    'marketing_source': 'Marketing Source (Do not fill anything if the leads are from Hubspot, EPOS clients)',
    'company_registration_date': 'Company Registration date / Date Established',
    'company_age': 'Company_Age',
    'company_age_group': 'Company_Age_Group',
    'uen_number': 'Company Registration Number (UEN)',
    'primary_ssic_code': 'Primary SSIC Code',
    'secondary_ssic_code': 'Secondary SSIC Code',
    'hubspot_id_company': 'Hubspot ID (Company)',
    'hubspot_id_deal': 'Hubspot ID(Deal)',
    'hubspot_id_contact': 'Hubspot ID(Contact)',
    'website_url': 'Website URL',
    'business_type': 'Business Type',
    'facebook_page': 'Facebook Page',
    'instagram_url': 'Instagram URL',
    'linkedin_url': 'Linkedin URL',
    'tiktok_url': 'Tik Tok URL',
    'ownership_type': 'Ownership Type',
    'parent_industry_type': 'Parent Industry Type',
    'industry_type': 'Industry Type',
    'sub_industry': 'Sub Industry',
    'business_model': 'Business model',
    'has_multiple_outlets': 'Presence of Multiple Outlets',
    'number_of_outlets': 'Number of Outlets (Write in #)',
    'region': 'Region',
    'planning_area': 'Planning Area',
    'business_location_type': 'Business Location Type',
    'registered_address_block_street': 'Registered Address (Block & Street)',
    'registered_address_unit': 'Registered Address (Unit #)',
    'registered_address_postal_code': 'Registered Address (Postal code)',
    'operational_address_block_street': 'Operational Address (Block & Street)',
    'operational_address_unit': 'Operational Address (Unit #)',
    'operational_address_postal_code': 'Operational Address (Postal Code)',
    'operational_address_type': 'Operational Address Type',
    'pic1_first_name': 'First Name',
    'pic1_last_name': 'Last Name',
    'pic1_designation': 'PIC Name 1 Designation',
    'pic1_contact_number': 'PIC NAME 1 Contact Number',
    'pic1_email': 'PIC 1 email address',
    'pic1_source': 'PIC 1 Source',
    'pic2_first_name': 'First Name 2',
    'pic2_last_name': 'Last Name 2',
    'pic2_designation': 'PIC Name 2 Designation',
    'pic2_contact_number': 'PIC NAME 2 Contact Number',
    'pic2_email': 'PIC 2 email address',
    'pic2_source': 'PIC 2 Source',
    'pic3_first_name': 'First Name 3',
    'pic3_last_name': 'Last Name 3',
    'pic3_designation': 'PIC Name 3 Designation',
    'pic3_contact_number': 'PIC NAME 3 Contact Number',
    'pic3_email': 'PIC 3 email address',
    'pic3_source': 'PIC 3 Source',
    'social_media_contact': 'FB/Insta/Tik Tok/Linkedin Contact',
    'is_current_epos_client': 'Current ePOS Client ?',
    'current_epos_product': 'If ePOS Client, which product they are using?',
    'is_gov_list_deal': 'Is this deal part of the Gov List?',
    'source_market_researcher': 'Source from Market Researcher',
    'is_phone_verified': 'Phone number Verified ?',
    'telesales_incharge': 'Tele Sales Incharge',
    'date_first_call': 'Date of the 1st Call',
    'pic1_call_status': 'PIC 1 Call Status',
    'pic2_call_status': 'PIC 2 Call Status',
    'pic3_call_status': 'PIC 3 Call Status',
    'call_outcome': 'Call Outcome',
    'demo_outcome': 'Demo Outcome',
    'pic_verified': 'PIC Verified',
    'date_first_followup': 'Date of the 1st Follow up call',
    'date_second_followup': 'Date of the 2nd follow up call',
    'info_third_followup_onwards': 'Information on the 3rd follow up onwards',
    'material_sent': 'Material Sent?',
    'date_meeting_booked': 'Date of Call When a Meeting Was Booked',
    'date_meeting_happened': 'Date the Meeting Happened',
    'commission_date': 'Commission_Date',
    'commission_amount': 'Commission_Amount',
    'commission_bonus': 'Commission_Bonus',
    'sales_won': 'Sales Won',
    'sales_won_amount': 'Sales Won Amount',
    'main_product': 'Main product',
    'notes_challenges': 'Notes/Challenges',
    'products_used_epos': 'Products Used (If ePOS clients)',
    'reschedule_count': 'Reschedule Count',
}

# --- FUNCTIONS ---

def get_db_data():
    """Extract data from PostgreSQL."""
    logging.info("Connecting to PostgreSQL...")
    db_pool = psycopg2.pool.ThreadedConnectionPool(
        1, 5, host=PG_HOST, port=int(PG_PORT), dbname=PG_DB, 
        user=PG_USER, password=PG_PASSWORD, cursor_factory=psycopg2.extras.RealDictCursor
    )
    conn = db_pool.getconn()
    try:
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM "leads"')
        df = pd.DataFrame(cursor.fetchall())
        cursor.close()
        return df
    finally:
        db_pool.putconn(conn)
        db_pool.closeall()

def transform_data(df):
    """Rename columns based on the mapping."""
    logging.info("Transforming data...")
    return df.rename(columns=RENAME_DICT)

def upload_to_sharepoint(df):
    """Upload DataFrame directly to SharePoint via Graph API."""
    logging.info("Uploading to SharePoint...")
    
    # Authenticate
    app = msal.ConfidentialClientApplication(
        CLIENT_ID, client_credential=CLIENT_SECRET,
        authority=f"https://login.microsoftonline.com/{TENANT_ID}"
    )
    token = app.acquire_token_for_client(scopes=["https://graph.microsoft.com/.default"])["access_token"]
    
    # Get Drive ID
    resp = requests.get(f"https://graph.microsoft.com/v1.0/sites/{SITE_ID}/drives", 
                        headers={"Authorization": f"Bearer {token}"})
    drive_id = next(d["id"] for d in resp.json()["value"] if d["name"] in ("Documents", "Shared Documents"))
    
    # Upload
    csv_buffer = io.StringIO()
    df.to_csv(csv_buffer, index=False)
    url = f"https://graph.microsoft.com/v1.0/sites/{SITE_ID}/drives/{drive_id}/root:/{OUTPUT_FILENAME}:/content"
    
    response = requests.put(url, headers={"Authorization": f"Bearer {token}"}, data=csv_buffer.getvalue().encode('utf-8'))
    
    if response.status_code in (200, 201):
        logging.info("Successfully uploaded to SharePoint.")
    else:
        raise Exception(f"Upload failed: {response.text}")

# --- MAIN EXECUTION ---

if __name__ == "__main__":
    try:
        data = get_db_data()
        transformed_data = transform_data(data)
        upload_to_sharepoint(transformed_data)
        logging.info("Process completed successfully.")
    except Exception as e:
        logging.error(f"Critical error: {e}")