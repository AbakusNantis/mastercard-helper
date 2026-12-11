"""Receipt tracking without a dependency on the web interface.

Importing the package does not create files or start the application.
"""
from .service import ReceiptService

__all__ = ['ReceiptService']
