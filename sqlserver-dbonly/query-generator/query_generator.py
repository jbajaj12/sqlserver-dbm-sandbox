import yaml
import random
from datetime import datetime
from faker import Faker
import pyodbc
import logging
import time
import signal
import sys

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
fake = Faker()

class QueryGenerator:
    def __init__(self, config_path='config.yaml'):
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)
        self.db_connections = {}
        self.running = True
        self.setup_signal_handlers()

    def setup_signal_handlers(self):
        """Setup handlers for graceful shutdown"""
        signal.signal(signal.SIGTERM, self.handle_shutdown)
        signal.signal(signal.SIGINT, self.handle_shutdown)

    def handle_shutdown(self, signum, frame):
        """Handle shutdown signals"""
        logger.info("Received shutdown signal. Cleaning up...")
        self.running = False
        self.close_connections()
        sys.exit(0)

    def setup_connections(self):
        self.close_connections()
        self.db_connections = {}

        for db_type, db_config in self.config['databases'].items():
            if not db_config.get('enabled', False):
                continue

            try:
                conn_str = f"DRIVER={{ODBC Driver 18 for SQL Server}};SERVER={db_config['host']},{db_config['port']};DATABASE={db_config['database']};UID={db_config['user']};PWD={db_config['password']};TrustServerCertificate=yes"
                self.db_connections[db_type] = pyodbc.connect(conn_str)
                logger.info(f"Successfully connected to {db_type} (database: {db_config['database']})")
            except Exception as e:
                logger.error(f"Failed to connect to {db_type}: {str(e)}")

    def wait_for_connections(self, max_retries=30):
        """Wait for at least one enabled database to accept connections"""
        for attempt in range(max_retries):
            logger.info(f"Checking database connections (attempt {attempt + 1}/{max_retries})")
            self.setup_connections()

            if self.db_connections:
                logger.info("Database connections are ready")
                return True

            logger.info("No database connections available yet. Waiting before retrying...")
            time.sleep(2)

        return False

    def check_table_exists(self, db_type, table_name):
        try:
            with self.db_connections[db_type].cursor() as cursor:
                cursor.execute(f"SELECT COUNT(*) FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_NAME = '{table_name}'")
                exists = cursor.fetchone()[0] > 0
                if exists:
                    logger.info(f"Table '{table_name}' exists in {db_type}")
                else:
                    logger.info(f"Table '{table_name}' does not exist in {db_type}")
                return exists
        except Exception as e:
            logger.error(f"Error checking table existence: {str(e)}")
            return False

    def check_all_tables_exist(self):
        """Check if all required tables exist in all databases"""
        if not self.db_connections:
            logger.info("No database connections available yet")
            return False

        for db_type in self.db_connections:
            for table in self.config['query_generation']['tables'].keys():
                if not self.check_table_exists(db_type, table):
                    return False
        return True

    def wait_for_tables(self, max_retries=30):
        """Wait for all tables to be created"""
        for attempt in range(max_retries):
            logger.info(f"Checking tables (attempt {attempt + 1}/{max_retries})")
            if self.check_all_tables_exist():
                logger.info("All tables are ready")
                return True
            logger.info("Waiting for tables to be created...")
            time.sleep(2)
        return False

    def generate_random_value(self, column_name):
        """Generate appropriate random value based on column name"""
        if column_name in ['price']:
            return str(fake.random_number(digits=2, fix_len=True) + fake.random_number(digits=2) / 100)
        elif column_name in ['quantity']:
            return str(fake.random_int(min=1, max=100))
        elif column_name in ['created_at', 'updated_at']:
            return fake.date_time().strftime('%Y-%m-%d %H:%M:%S')
        elif column_name in ['status']:
            return random.choice(['active', 'inactive', 'pending', 'completed'])
        elif column_name in ['email']:
            return fake.email()
        elif column_name in ['name']:
            return fake.name()
        else:
            return fake.text(max_nb_chars=50)

    def get_non_identity_columns(self, table):
        """Get list of columns excluding identity columns for a specific table"""
        return [col for col in self.config['query_generation']['tables'][table]['columns'] 
                if col != 'id']

    def generate_select_query(self, table):
        columns = random.sample(self.get_non_identity_columns(table), 
                              random.randint(1, len(self.get_non_identity_columns(table))))
        where_column = random.choice(self.get_non_identity_columns(table))
        where_clause = f"WHERE {where_column} = '{self.generate_random_value(where_column)}'"
        return f"SELECT {', '.join(columns)} FROM {table} {where_clause}"

    def generate_insert_query(self, table):
        columns = random.sample(self.get_non_identity_columns(table), 
                              random.randint(1, len(self.get_non_identity_columns(table))))
        values = [f"'{self.generate_random_value(col)}'" for col in columns]
        return f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({', '.join(values)})"

    def generate_update_query(self, table):
        set_columns = random.sample(self.get_non_identity_columns(table), 
                                  random.randint(1, len(self.get_non_identity_columns(table))))
        set_clause = ', '.join([f"{col} = '{self.generate_random_value(col)}'" for col in set_columns])
        where_column = random.choice(self.get_non_identity_columns(table))
        where_clause = f"WHERE {where_column} = '{self.generate_random_value(where_column)}'"
        return f"UPDATE {table} SET {set_clause} {where_clause}"

    def generate_query(self):
        query_type = random.choice(self.config['query_generation']['query_types'])
        table = random.choice(list(self.config['query_generation']['tables'].keys()))
        
        query_generators = {
            'SELECT': self.generate_select_query,
            'INSERT': self.generate_insert_query,
            'UPDATE': self.generate_update_query
        }
        
        return query_generators[query_type](table)

    def execute_query(self, db_type, query):
        if db_type not in self.db_connections:
            logger.error(f"No connection available for {db_type}")
            return False

        try:
            with self.db_connections[db_type].cursor() as cursor:
                cursor.execute(query)
                self.db_connections[db_type].commit()
                logger.info(f"Successfully executed query on {db_type}: {query}")
                return True
        except Exception as e:
            logger.error(f"Failed to execute query on {db_type}: {str(e)}")
            return False

    def generate_and_execute_queries(self):
        """Generate and execute a batch of queries"""
        for _ in range(self.config['query_generation']['num_queries']):
            if not self.running:
                break
            query = self.generate_query()
            db_type = random.choice(list(self.db_connections.keys()))
            self.execute_query(db_type, query)

    def run(self):
        """Main run loop"""
        # SQL Server may be running before init.sql has created MyDatabase.
        if not self.wait_for_connections():
            logger.error("Failed to connect to any enabled databases")
            return

        # Wait for tables to be created
        if not self.wait_for_tables():
            logger.error("Failed to wait for tables to be created")
            return

        logger.info("Starting continuous query generation...")
        while self.running:
            try:
                self.generate_and_execute_queries()
                logger.info(f"Completed batch of {self.config['query_generation']['num_queries']} queries. Waiting before next batch...")
                time.sleep(5)  # Wait 5 seconds between batches
            except Exception as e:
                logger.error(f"Error in main loop: {str(e)}")
                time.sleep(5)  # Wait before retrying

    def close_connections(self):
        for db_type, conn in self.db_connections.items():
            try:
                conn.close()
                logger.info(f"Closed connection to {db_type}")
            except Exception as e:
                logger.error(f"Error closing connection to {db_type}: {str(e)}")

def main():
    # Add initial delay to ensure database is ready
    logger.info("Waiting for database to be ready...")
    time.sleep(10)
    
    generator = QueryGenerator()
    try:
        generator.run()
    except KeyboardInterrupt:
        logger.info("Received keyboard interrupt. Shutting down...")
        generator.handle_shutdown(signal.SIGINT, None)
    finally:
        generator.close_connections()

if __name__ == "__main__":
    main() 