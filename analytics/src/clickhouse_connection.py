import os
import logging
import clickhouse_connect


logger = logging.getLogger(__name__)


class ClickHouseConnectionManager:
    """Manage ClickHouse client connections."""

    def __init__(self):
        self.host = os.getenv("CLICKHOUSE_HOST", "localhost")
        self.port = int(os.getenv("CLICKHOUSE_PORT", "8123"))
        self.username = os.getenv("CLICKHOUSE_USER", "default")
        self.password = os.getenv("CLICKHOUSE_PASSWORD", "")
        self.database = os.getenv("CLICKHOUSE_DATABASE", "cognistream")

        self.client = None

    def get_client(self):
        """Create and reuse a ClickHouse client."""

        if self.client is None:
            try:
                self.client = clickhouse_connect.get_client(
                    host=self.host,
                    port=self.port,
                    username=self.username,
                    password=self.password,
                    database=self.database,
                    connect_timeout=10,
                    send_receive_timeout=30,
                )

                logger.info("ClickHouse client created successfully.")

            except Exception as error:
                logger.exception("ClickHouse connection failed.")
                raise ConnectionError(
                    "Unable to connect to ClickHouse."
                ) from error

        return self.client

    def test_connection(self):
        """Check whether ClickHouse is reachable."""

        try:
            client = self.get_client()
            return client.ping()

        except Exception:
            logger.exception("ClickHouse connection test failed.")
            return False

    def close(self):
        """Close the ClickHouse client."""

        if self.client is not None:
            self.client.close()
            self.client = None
            logger.info("ClickHouse connection closed.")


# Shared connection manager
_connection_manager = ClickHouseConnectionManager()


def get_clickhouse_client():
    """Backward-compatible client access."""

    return _connection_manager.get_client()