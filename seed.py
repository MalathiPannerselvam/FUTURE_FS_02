import os
import sqlite3
from datetime import datetime, timedelta
import db

def seed_database():
    print("Initializing CRM database...")
    # Initialize the tables if they don't exist
    db.init_db()
    
    conn = db.get_db_connection()
    cursor = conn.cursor()
    
    # 1. Clear existing data
    print("Clearing existing tables...")
    cursor.execute("DELETE FROM users")
    cursor.execute("DELETE FROM leads")
    cursor.execute("DELETE FROM notes")
    cursor.execute("DELETE FROM sessions")
    cursor.execute("DELETE FROM sqlite_sequence WHERE name IN ('users', 'leads', 'notes', 'sessions')")
    conn.commit()
    conn.close()
    
    # 2. Add Default Admin User
    print("Creating default admin user (admin / admin123)...")
    db.create_admin_user('admin', 'admin123')
    
    # 3. Add Mock Leads with dynamic dates spread over the last week
    print("Seeding mock leads...")
    now = datetime.now()
    
    # Structure: (name, email, phone, company, message, source, status, days_ago)
    mock_leads_data = [
        # New Leads
        ("Sophia Martinez", "sophia.m@nexusmedia.com", "+1 (555) 019-2834", "Nexus Media", 
         "Interested in custom website redesign and SEO services. Budget around $5k.", "Website", "new", 0),
        ("Liam Vance", "vance.l@quantumtech.io", "+1 (555) 482-1920", "Quantum Tech", 
         "Found you guys on LinkedIn. We need a SaaS dashboard built using React and Node.", "LinkedIn", "new", 0),
        ("Olivia Chen", "o.chen@aurorafashion.store", "+1 (555) 938-4821", "Aurora Fashion Store", 
         "Looking to transition from Shopify to a fully custom headless e-commerce store.", "Google", "new", 1),
        ("Oliver Thorne", "oliver.t@thornemedia.com", "+1 (555) 456-7890", "Thorne Media Group", 
         "Need help building an interactive streaming dashboard for content creators.", "Instagram", "new", 2),
        ("Noah Miller", "noah.miller@greenwood.org", "+1 (555) 302-8591", "Greenwood Non-Profit", 
         "We need a revamp of our donation portal and volunteer signup forms.", "Referral", "new", 3),
         
        # Contacted Leads
        ("Emma Watson", "e.watson@horizonconsulting.com", "+1 (555) 839-2045", "Horizon Consulting", 
         "Looking for a partner agency to outsource our client's web app development.", "LinkedIn", "contacted", 4),
        ("Ethan Hunt", "ethan@impossible.solutions", "+1 (555) 901-2093", "Impossible Solutions", 
         "Need a secure client intake dashboard with encrypted databases. Urgent.", "Referral", "contacted", 5),
        ("Ava Hayes", "ava.h@hayeslaw.com", "+1 (555) 654-3210", "Hayes Law Group", 
         "Interested in a client intake system matching our compliance needs.", "Referral", "contacted", 5),
         
        # Converted Leads
        ("Isabella Rossi", "isabella@rossi-design.it", "+39 (02) 8392-1029", "Rossi Design Group", 
         "We require a high-end minimalist architect portfolio showcase.", "Website", "converted", 6),
        ("Sophia Carter", "sophia@cartertech.com", "+1 (555) 789-0123", "Carter Tech", 
         "Need a bespoke consultation calendar and scheduling integration.", "Google", "converted", 6),
        ("Lucas Reed", "lucas.r@quantumdigital.com", "+1 (555) 321-0987", "Quantum Digital", 
         "Inquiry regarding full stack development retainer options.", "LinkedIn", "converted", 6)
    ]
    
    lead_ids = {}
    for name, email, phone, company, msg, src, status, days_ago in mock_leads_data:
        # Create timestamps spread back in time
        created_time = now - timedelta(days=days_ago, hours=3)
        created_str = created_time.strftime('%Y-%m-%d %H:%M:%S')
        
        lead_id = db.create_lead(name, email, phone, company, msg, src, status, created_at=created_str)
        lead_ids[name] = (lead_id, created_time)
        print(f"  Added Lead: {name} (ID: {lead_id}, Created: {created_str})")
        
    # 4. Add Follow-up Notes
    print("Seeding follow-up notes...")
    
    # Note Structure: (lead_name, note_content, days_offset_from_lead_creation)
    mock_notes_data = [
        # Emma Watson notes
        ("Emma Watson", "Emailed Emma to schedule an intro call. Waiting for response.", 0),
        ("Emma Watson", "Intro call scheduled for next Tuesday at 2 PM. She is interested in our dev pricing.", 1),
        
        # Ethan Hunt notes
        ("Ethan Hunt", "Left a voicemail. Need to confirm project specifications and deadline.", 0),
        ("Ethan Hunt", "Ethan returned the call. Discussed custom API integrations. Sent preliminary invoice.", 0.5),
        ("Ethan Hunt", "He reviewed the invoice, requested a minor change in scope regarding support.", 1.2),
        
        # Isabella Rossi notes
        ("Isabella Rossi", "Initial inquiry received via form.", 0),
        ("Isabella Rossi", "Scheduled Zoom demo of past portfolio work.", 0.8),
        ("Isabella Rossi", "Demo completed. Client loved the Rossi Design mockups. Contract sent.", 1.5),
        ("Isabella Rossi", "Contract signed! Initial deposit invoice paid. Project kicking off next week.", 2.5),
        
        # Sophia Carter notes
        ("Sophia Carter", "Spoke to Sophia at the local tech meetup. She submitted a lead via website.", 0),
        ("Sophia Carter", "Introductory call done. Discussed scheduling systems. Sent proposal.", 0.6),
        ("Sophia Carter", "Proposal accepted! Project kicked off.", 1.8),
        
        # Lucas Reed notes
        ("Lucas Reed", "LinkedIn outreach lead. Scheduled scoping call.", 0),
        ("Lucas Reed", "Scoping call completed. Discussed retainer terms. Signed contract.", 1.1)
    ]
    
    for lead_name, content, days_offset in mock_notes_data:
        lead_id, lead_created_time = lead_ids[lead_name]
        note_time = lead_created_time + timedelta(days=days_offset)
        note_str = note_time.strftime('%Y-%m-%d %H:%M:%S')
        
        db.add_note_to_lead(lead_id, content, created_at=note_str)
        print(f"  Added Note for {lead_name} (Lead ID: {lead_id}, Note Date: {note_str})")
        
    print("Database seeding completed successfully!")

if __name__ == '__main__':
    seed_database()
