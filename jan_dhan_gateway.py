import pandas as pd
import hashlib
import json
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional
import os
from pathlib import Path

class JanDhanGateway:
    """
    Jan-Dhan Gateway - Fraud-Proof Sequential Validation Engine
    """
    
    def __init__(self, registry_file: str, initial_budget: float = 1000000):
        """
        Initialize the Jan-Dhan Gateway system
        
        Args:
            registry_file: Path to the Excel registry file
            initial_budget: Initial budget in INR
        """
        self.registry_file = registry_file
        self.initial_budget = initial_budget
        self.remaining_budget = initial_budget
        self.system_status = "Active"  # Active, Paused, Frozen
        self.transaction_count = 0
        self.ledger_file = "transaction_ledger.txt"
        self.ledger_hash_file = "ledger_integrity.hash"
        self.processed_hashes = set()  # For replay detection
        
        # Load registry data
        self.load_registry()
        
        # Initialize ledger if it doesn't exist
        self.initialize_ledger()
        
    def load_registry(self):
        """Load and validate the registry data"""
        try:
            self.registry_df = pd.read_excel(self.registry_file, sheet_name='Jan_Dhan_Registry_Advanced')
            # Convert Citizen_ID to string to preserve leading zeros
            self.registry_df['Citizen_ID'] = self.registry_df['Citizen_ID'].astype(str).str.zfill(12)
            
            # Create lookup dictionaries for faster access
            self.registry_lookup = {}
            for _, row in self.registry_df.iterrows():
                citizen_hash = self.hash_citizen_id(row['Citizen_ID'])
                self.registry_lookup[citizen_hash] = row.to_dict()
                
        except Exception as e:
            print(f"Error loading registry: {e}")
            raise
    
    def hash_citizen_id(self, citizen_id: str) -> str:
        """
        Convert Citizen_ID to SHA-256 hash
        
        Args:
            citizen_id: 12-digit citizen ID
            
        Returns:
            SHA-256 hash as hexadecimal string
        """
        return hashlib.sha256(citizen_id.encode()).hexdigest()
    
    def calculate_line_hash(self, timestamp: str, citizen_hash: str, scheme: str, 
                           amount: float, previous_hash: str) -> str:
        """
        Calculate hash for a ledger line
        
        Args:
            timestamp: Transaction timestamp
            citizen_hash: Hashed citizen ID
            scheme: Scheme name
            amount: Transaction amount
            previous_hash: Previous line hash
            
        Returns:
            SHA-256 hash of the combined data
        """
        data = f"{timestamp}{citizen_hash}{scheme}{amount}{previous_hash}"
        return hashlib.sha256(data.encode()).hexdigest()
    
    def calculate_file_hash(self) -> str:
        """Calculate SHA-256 hash of the entire ledger file"""
        if not os.path.exists(self.ledger_file):
            return hashlib.sha256("".encode()).hexdigest()
        
        with open(self.ledger_file, 'rb') as f:
            file_content = f.read()
        return hashlib.sha256(file_content).hexdigest()
    
    def verify_ledger_integrity(self) -> bool:
        """
        Verify the integrity of the entire ledger
        
        Returns:
            True if ledger is intact, False if tampered
        """
        if not os.path.exists(self.ledger_file):
            return True
        
        current_hash = self.calculate_file_hash()
        
        if os.path.exists(self.ledger_hash_file):
            with open(self.ledger_hash_file, 'r') as f:
                stored_hash = f.read().strip()
            
            if current_hash != stored_hash:
                self.system_status = "Frozen"
                print("⚠️ LEDGER TAMPERING DETECTED! System frozen.")
                return False
        
        return True
    
    def initialize_ledger(self):
        """Initialize the ledger with genesis block if needed"""
        if not os.path.exists(self.ledger_file):
            genesis_timestamp = datetime.now().isoformat()
            genesis_hash = self.calculate_line_hash(
                genesis_timestamp, "GENESIS", "GENESIS", 0, "0"*64
            )
            
            with open(self.ledger_file, 'w') as f:
                f.write(f"Timestamp|CitizenHash|Scheme|Amount|PreviousHash|CurrentHash\n")
                f.write(f"{genesis_timestamp}|GENESIS|GENESIS|0|{'0'*64}|{genesis_hash}\n")
            
            # Store initial file hash
            with open(self.ledger_hash_file, 'w') as f:
                f.write(self.calculate_file_hash())
    
    def get_last_line_hash(self) -> str:
        """Get the hash of the last line in the ledger"""
        try:
            with open(self.ledger_file, 'r') as f:
                lines = f.readlines()
                if len(lines) > 1:  # Skip header
                    last_line = lines[-1].strip()
                    parts = last_line.split('|')
                    return parts[-1]  # CurrentHash is last element
        except:
            pass
        return "0"*64
    
    def check_replay_attack(self, citizen_hash: str, amount: float, scheme: str) -> bool:
        """
        Check if transaction is a replay attack
        
        Args:
            citizen_hash: Hashed citizen ID
            amount: Transaction amount
            scheme: Scheme name
            
        Returns:
            True if replay detected, False otherwise
        """
        transaction_key = f"{citizen_hash}_{scheme}_{amount}_{datetime.now().strftime('%Y%m%d%H')}"
        if transaction_key in self.processed_hashes:
            return True
        
        self.processed_hashes.add(transaction_key)
        return False
    
    # Gate 1: Eligibility Gate
    def check_eligibility(self, citizen_hash: str, scheme: str) -> Tuple[bool, str]:
        """
        Gate 1: Check citizen eligibility
        
        Args:
            citizen_hash: Hashed citizen ID
            scheme: Requested scheme
            
        Returns:
            Tuple of (is_eligible, message)
        """
        if citizen_hash not in self.registry_lookup:
            return False, "Citizen not found in registry"
        
        citizen = self.registry_lookup[citizen_hash]
        
        # Check account status
        if citizen['Account_Status'] != 'Active':
            return False, f"Account is {citizen['Account_Status']}, must be Active"
        
        # Check Aadhaar linkage
        if not citizen['Aadhaar_Linked']:
            return False, "Aadhaar must be linked to account"
        
        # Check scheme eligibility
        eligible_schemes = str(citizen['Scheme_Eligibility']).split(',')
        if scheme not in eligible_schemes:
            return False, f"Not eligible for {scheme} scheme"
        
        # Check claim count
        if citizen['Claim_Count'] >= 3:
            return False, "Claim count exceeded (max 3) - Requires manual review"
        
        return True, "Eligible"
    
    # Gate 2: Budget Gate
    def check_budget(self, amount: float) -> Tuple[bool, str]:
        """
        Gate 2: Check budget availability
        
        Args:
            amount: Amount to be disbursed
            
        Returns:
            Tuple of (has_budget, message)
        """
        if self.remaining_budget <= 0:
            self.system_status = "Frozen"
            return False, "Budget exhausted - System frozen"
        
        if amount > self.remaining_budget:
            return False, f"Insufficient budget. Required: ₹{amount}, Available: ₹{self.remaining_budget}"
        
        return True, "Budget available"
    
    # Gate 3: Frequency Gate
    def check_frequency(self, citizen_hash: str) -> Tuple[bool, str]:
        """
        Gate 3: Check 30-day claim frequency rule
        
        Args:
            citizen_hash: Hashed citizen ID
            
        Returns:
            Tuple of (can_claim, message)
        """
        citizen = self.registry_lookup[citizen_hash]
        
        if pd.isna(citizen['Last_Claim_Date']):
            return True, "No previous claims"
        
        last_claim = pd.to_datetime(citizen['Last_Claim_Date'])
        days_since_claim = (datetime.now() - last_claim).days
        
        if days_since_claim < 30:
            return False, f"Must wait {30 - days_since_claim} more days before next claim"
        
        return True, "Frequency check passed"
    
    def append_to_ledger(self, citizen_hash: str, scheme: str, amount: float) -> bool:
        """
        Append approved transaction to immutable ledger
        
        Args:
            citizen_hash: Hashed citizen ID
            scheme: Scheme name
            amount: Transaction amount
            
        Returns:
            True if appended successfully
        """
        timestamp = datetime.now().isoformat()
        previous_hash = self.get_last_line_hash()
        current_hash = self.calculate_line_hash(timestamp, citizen_hash, scheme, amount, previous_hash)
        
        # Verify ledger integrity before writing
        if not self.verify_ledger_integrity():
            return False
        
        line = f"{timestamp}|{citizen_hash}|{scheme}|{amount}|{previous_hash}|{current_hash}\n"
        
        try:
            with open(self.ledger_file, 'a') as f:
                f.write(line)
            
            # Update file hash
            with open(self.ledger_hash_file, 'w') as f:
                f.write(self.calculate_file_hash())
            
            return True
        except Exception as e:
            print(f"Error writing to ledger: {e}")
            return False
    
    def process_transaction(self, citizen_id: str, scheme: str) -> Dict:
        """
        Process a transaction through all three gates
        
        Args:
            citizen_id: 12-digit citizen ID
            scheme: Scheme name
            
        Returns:
            Dictionary with transaction result
        """
        result = {
            'timestamp': datetime.now().isoformat(),
            'citizen_id': citizen_id,
            'scheme': scheme,
            'status': 'REJECTED',
            'gates_passed': [],
            'message': '',
            'transaction_id': None
        }
        
        # Check system status first
        if self.system_status != "Active":
            result['message'] = f"System is {self.system_status}. Cannot process transactions."
            return result
        
        # Generate citizen hash
        citizen_hash = self.hash_citizen_id(citizen_id)
        
        # Check for replay attack
        if self.check_replay_attack(citizen_hash, 0, scheme):  # Amount will be added later
            result['message'] = "Replay attack detected! Transaction blocked."
            return result
        
        # Gate 1: Eligibility
        eligible, message = self.check_eligibility(citizen_hash, scheme)
        if not eligible:
            result['message'] = f"Gate 1 (Eligibility) Failed: {message}"
            return result
        result['gates_passed'].append('Eligibility')
        
        # Get scheme amount from registry
        citizen = self.registry_lookup[citizen_hash]
        amount = float(citizen['Scheme_Amount'])
        
        # Gate 2: Budget
        has_budget, message = self.check_budget(amount)
        if not has_budget:
            result['message'] = f"Gate 2 (Budget) Failed: {message}"
            return result
        result['gates_passed'].append('Budget')
        
        # Gate 3: Frequency
        can_claim, message = self.check_frequency(citizen_hash)
        if not can_claim:
            result['message'] = f"Gate 3 (Frequency) Failed: {message}"
            return result
        result['gates_passed'].append('Frequency')
        
        # All gates passed - process transaction
        if self.append_to_ledger(citizen_hash, scheme, amount):
            # Update budget and counters
            self.remaining_budget -= amount
            self.transaction_count += 1
            
            # Update citizen's claim count and last claim date in memory
            citizen['Claim_Count'] += 1
            citizen['Last_Claim_Date'] = datetime.now()
            
            # Check if budget exhausted
            if self.remaining_budget <= 0:
                self.system_status = "Frozen"
                message = "Budget exhausted after this transaction"
            
            result['status'] = 'APPROVED'
            result['amount'] = amount
            result['remaining_budget'] = self.remaining_budget
            result['message'] = f"Transaction approved. Amount: ₹{amount}"
            
            # Generate transaction ID (last 8 chars of current line hash)
            with open(self.ledger_file, 'r') as f:
                lines = f.readlines()
                last_line = lines[-1].strip()
                result['transaction_id'] = last_line.split('|')[-1][:8]
        
        return result
    
    def emergency_pause(self):
        """Emergency pause system"""
        self.system_status = "Paused"
        print("⚠️ SYSTEM PAUSED by administrator")
    
    def resume_system(self):
        """Resume system after pause"""
        if self.system_status == "Paused":
            if self.verify_ledger_integrity():
                self.system_status = "Active"
                print("✅ System resumed")
            else:
                print("❌ Cannot resume: Ledger integrity check failed")
    
    def get_dashboard(self) -> Dict:
        """Get admin dashboard information"""
        return {
            'system_status': self.system_status,
            'remaining_budget': self.remaining_budget,
            'transaction_count': self.transaction_count,
            'ledger_integrity': self.verify_ledger_integrity(),
            'total_citizens': len(self.registry_lookup),
            'initial_budget': self.initial_budget
        }
    
    def view_ledger(self, lines: int = 10):
        """View recent ledger entries"""
        try:
            with open(self.ledger_file, 'r') as f:
                all_lines = f.readlines()
                print("\n=== RECENT LEDGER ENTRIES ===")
                print(all_lines[0].strip())  # Header
                for line in all_lines[-lines:]:
                    print(line.strip())
        except Exception as e:
            print(f"Error reading ledger: {e}")


# Admin Interface Class
class JanDhanAdmin:
    """Admin interface for Jan-Dhan Gateway"""
    
    def __init__(self, gateway: JanDhanGateway):
        self.gateway = gateway
    
    def show_dashboard(self):
        """Display admin dashboard"""
        while True:
            print("\n" + "="*50)
            print("JAN-DHAN GATEWAY ADMIN DASHBOARD")
            print("="*50)
            
            dashboard = self.gateway.get_dashboard()
            
            # Status indicator with color
            status = dashboard['system_status']
            if status == "Active":
                status_display = "✅ ACTIVE"
            elif status == "Paused":
                status_display = "⏸️ PAUSED"
            else:
                status_display = "❄️ FROZEN"
            
            print(f"\nSystem Status: {status_display}")
            print(f"Budget Remaining: ₹{dashboard['remaining_budget']:,.2f}")
            print(f"Transaction Count: {dashboard['transaction_count']}")
            print(f"Ledger Integrity: {'✅ OK' if dashboard['ledger_integrity'] else '❌ TAMPERED'}")
            print(f"Total Citizens: {dashboard['total_citizens']}")
            
            print("\n" + "-"*50)
            print("COMMANDS:")
            print("1. Process Transaction")
            print("2. Emergency Pause")
            print("3. Resume System")
            print("4. View Ledger")
            print("5. Check Citizen Status")
            print("6. View Statistics")
            print("7. Exit")
            print("-"*50)
            
            choice = input("\nEnter command (1-7): ").strip()
            
            if choice == '1':
                self.process_transaction_ui()
            elif choice == '2':
                self.gateway.emergency_pause()
            elif choice == '3':
                self.gateway.resume_system()
            elif choice == '4':
                self.gateway.view_ledger()
            elif choice == '5':
                self.check_citizen_status()
            elif choice == '6':
                self.show_statistics()
            elif choice == '7':
                print("Exiting admin dashboard...")
                break
            else:
                print("Invalid command. Please try again.")
    
    def process_transaction_ui(self):
        """UI for processing transactions"""
        print("\n=== PROCESS TRANSACTION ===")
        citizen_id = input("Enter 12-digit Citizen ID: ").strip()
        
        # Validate citizen ID
        if not citizen_id.isdigit() or len(citizen_id) != 12:
            print("❌ Invalid Citizen ID. Must be 12 digits.")
            return
        
        # Show available schemes (from first matching citizen for demo)
        # In production, this would fetch from registry
        print("\nAvailable Schemes (example): PM-KISAN, NSAP, RSBY, PMAY, MGNREGA")
        scheme = input("Enter Scheme: ").strip().upper()
        
        print("\nProcessing transaction...")
        result = self.gateway.process_transaction(citizen_id, scheme)
        
        print("\n" + "-"*30)
        print(f"Status: {'✅ APPROVED' if result['status'] == 'APPROVED' else '❌ REJECTED'}")
        print(f"Message: {result['message']}")
        if result['status'] == 'APPROVED':
            print(f"Amount: ₹{result.get('amount', 0):,.2f}")
            print(f"Transaction ID: {result.get('transaction_id', 'N/A')}")
            print(f"Remaining Budget: ₹{result.get('remaining_budget', 0):,.2f}")
        print("-"*30)
    
    def check_citizen_status(self):
        """Check status of a citizen"""
        print("\n=== CHECK CITIZEN STATUS ===")
        citizen_id = input("Enter 12-digit Citizen ID: ").strip()
        
        if not citizen_id.isdigit() or len(citizen_id) != 12:
            print("❌ Invalid Citizen ID. Must be 12 digits.")
            return
        
        citizen_hash = self.gateway.hash_citizen_id(citizen_id)
        
        if citizen_hash in self.gateway.registry_lookup:
            citizen = self.gateway.registry_lookup[citizen_hash]
            print("\nCitizen Details:")
            print(f"Account Status: {citizen['Account_Status']}")
            print(f"Aadhaar Linked: {'✅ Yes' if citizen['Aadhaar_Linked'] else '❌ No'}")
            print(f"Claim Count: {citizen['Claim_Count']}/3")
            print(f"Last Claim: {citizen['Last_Claim_Date']}")
            print(f"Income Tier: {citizen['Income_Tier']}")
            print(f"Scheme Eligibility: {citizen['Scheme_Eligibility']}")
        else:
            print("❌ Citizen not found in registry")
    
    def show_statistics(self):
        """Show system statistics"""
        print("\n=== SYSTEM STATISTICS ===")
        
        # Calculate some statistics from registry
        active_accounts = sum(1 for c in self.gateway.registry_lookup.values() 
                            if c['Account_Status'] == 'Active')
        aadhaar_linked = sum(1 for c in self.gateway.registry_lookup.values() 
                            if c['Aadhaar_Linked'])
        
        print(f"Total Registered Citizens: {len(self.gateway.registry_lookup)}")
        print(f"Active Accounts: {active_accounts}")
        print(f"Aadhaar Linked: {aadhaar_linked}")
        print(f"Pending Linkage: {len(self.gateway.registry_lookup) - aadhaar_linked}")
        print(f"Budget Utilization: {(self.gateway.initial_budget - self.gateway.remaining_budget) / self.gateway.initial_budget * 100:.1f}%")


# Main execution
def main():
    """Main function to run the Jan-Dhan Gateway system"""
    
    # Check if registry file exists
    registry_file = "jan_dhan_registry_advanced.xlsx"
    
    if not os.path.exists(registry_file):
        print(f"❌ Registry file '{registry_file}' not found!")
        print("\nPlease ensure the file exists in the current directory.")
        print("Creating sample registry for testing...")
        
        # Create sample data for testing
        create_sample_registry(registry_file)
    
    try:
        # Initialize the gateway
        print("\n🚀 Initializing Jan-Dhan Gateway...")
        gateway = JanDhanGateway(registry_file, initial_budget=1000000)
        
        # Verify ledger integrity
        if gateway.verify_ledger_integrity():
            print("✅ Ledger integrity verified")
        else:
            print("⚠️ Warning: Ledger integrity check failed")
        
        # Start admin interface
        admin = JanDhanAdmin(gateway)
        admin.show_dashboard()
        
    except Exception as e:
        print(f"❌ Error initializing system: {e}")
        print("\nTroubleshooting tips:")
        print("1. Ensure the Excel file has the correct sheet name 'Jan_Dhan_Registry_Advanced'")
        print("2. Check that all required columns are present")
        print("3. Verify file permissions")


def create_sample_registry(filename):
    """Create a sample registry file for testing"""
    import numpy as np
    
    # Generate sample data
    np.random.seed(42)
    n_records = 2000
    
    # Citizen IDs (12-digit)
    citizen_ids = [str(np.random.randint(10**11, 10**12)) for _ in range(n_records)]
    
    # Income tiers
    income_tiers = np.random.choice(['Low', 'Middle', 'High'], n_records, p=[0.6, 0.3, 0.1])
    
    # Scheme eligibility
    schemes = ['PM-KISAN', 'NSAP', 'RSBY', 'PMAY', 'MGNREGA']
    scheme_eligibility = []
    for _ in range(n_records):
        num_schemes = np.random.randint(1, 4)
        eligible = ','.join(np.random.choice(schemes, num_schemes, replace=False))
        scheme_eligibility.append(eligible)
    
    # Scheme amounts
    scheme_amounts = {
        'PM-KISAN': 6000,
        'NSAP': 3000,
        'RSBY': 5000,
        'PMAY': 12000,
        'MGNREGA': 4000
    }
    
    scheme_amount = []
    for elig in scheme_eligibility:
        first_scheme = elig.split(',')[0]
        scheme_amount.append(scheme_amounts.get(first_scheme, 5000))
    
    # Last claim dates
    end_date = datetime.now()
    start_date = end_date - timedelta(days=180)
    date_range = (end_date - start_date).days
    last_claim_dates = [
        (start_date + timedelta(days=np.random.randint(0, date_range))).strftime('%Y-%m-%d')
        if np.random.random() > 0.3 else ''
        for _ in range(n_records)
    ]
    
    # Region codes
    region_codes = np.random.choice(['North', 'South', 'East', 'West', 'Central'], n_records)
    
    # Account status
    account_status = np.random.choice(['Active', 'Inactive', 'Suspended'], n_records, p=[0.85, 0.1, 0.05])
    
    # Aadhaar linked
    aadhaar_linked = np.random.choice([True, False], n_records, p=[0.9, 0.1])
    
    # Claim count (0-5)
    claim_count = np.random.choice([0, 1, 2, 3, 4, 5], n_records, p=[0.3, 0.25, 0.2, 0.15, 0.05, 0.05])
    
    # Create DataFrame
    df = pd.DataFrame({
        'Citizen_ID': citizen_ids,
        'Income_Tier': income_tiers,
        'Scheme_Eligibility': scheme_eligibility,
        'Scheme_Amount': scheme_amount,
        'Last_Claim_Date': last_claim_dates,
        'Region_Code': region_codes,
        'Account_Status': account_status,
        'Aadhaar_Linked': aadhaar_linked,
        'Claim_Count': claim_count
    })
    
    # Save to Excel
    with pd.ExcelWriter(filename, engine='openpyxl') as writer:
        df.to_excel(writer, sheet_name='Jan_Dhan_Registry_Advanced', index=False)
    
    print(f"✅ Sample registry created with {n_records} records")


if __name__ == "__main__":
    main()