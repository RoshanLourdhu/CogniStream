from src.clickhouse_connection import (
    ClickHouseConnectionManager,
)


def main():
    manager = ClickHouseConnectionManager()

    print("Testing ClickHouse connection...")

    if manager.test_connection():
        print("SUCCESS: ClickHouse connected!")

        client = manager.get_client()
        result = client.query("SELECT version()")

        print("ClickHouse version:", result.result_rows[0][0])

    else:
        print("FAILED: ClickHouse connection unsuccessful.")

    manager.close()


if __name__ == "__main__":
    main()