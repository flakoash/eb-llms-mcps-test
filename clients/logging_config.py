import logging


class LoggingConfig:
    """
    Configuration for logging in the MCP client.
    """
    def __init__(self, level: str = 'INFO', format: str = '%(asctime)s - %(message)s') -> None:
        self.level = level
        self.format = format
        self.logger = self._setup_logging()
        
    def _setup_logging(self) -> logging.Logger:
        """
        Set up the logging configuration.
        """
        logging.basicConfig(level=self.level, format=self.format)
        logger = logging.getLogger(__name__)
        
        return logger


