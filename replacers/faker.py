import logging
from datetime import datetime
from faker import Faker
from replacers.base import BaseReplacer
from replacers.mapping import MappingRegistry
from detectors.base import PIIEntity

logger = logging.getLogger(__name__)


class FakerReplacer(BaseReplacer):
    """
    Generates realistic synthetics (Names, Addresses, Emails, Dates, etc.)
    using python-faker. Uses MappingRegistry to keep values stable.
    """

    def __init__(self, seed: int = 42, locale: str = "en_US") -> None:
        """
        Initialize Faker and bind local mapping cache registry.
        
        Args:
            seed (int): Random state seed.
            locale (str): Geographic/linguistic profile context.
        """
        self.seed = seed
        self.locale = locale
        self.fake = Faker(locale)
        Faker.seed(seed)
        self.mapping_registry = MappingRegistry()

    def replace(self, entity: PIIEntity) -> str:
        """
        Produce a type-matched fake string using Faker.
        
        Args:
            entity (PIIEntity): Detected PII item details.
            
        Returns:
            str: Synthesized value mapping.
        """
        original = entity.original_value
        entity_type = entity.entity_type.upper()
        
        # We delegate value generation to the type-specific faker helper
        def generate_fake() -> str:
            if entity_type == "FULL_NAME":
                return self.fake.name()
            elif entity_type == "EMAIL":
                return self._generate_fake_email(original)
            elif entity_type == "PHONE":
                return self._generate_fake_phone(original)
            elif entity_type == "COMPANY_NAME":
                return self.fake.company()
            elif entity_type in ("MAILING_ADDRESS", "ADDRESS"):
                return self.fake.address().replace("\n", ", ")
            elif entity_type == "SSN":
                return self.fake.ssn()
            elif entity_type == "CREDIT_CARD":
                return self.fake.credit_card_number()
            elif entity_type == "DATE_OF_BIRTH":
                return self._generate_fake_dob(original)
            elif entity_type in ("IP_ADDRESS", "IPV4", "IP"):
                return self.fake.ipv4()
            else:
                # Default generic fallback placeholder
                return f"[FAKE_{entity_type}]"

        # Query the registry to get consistent pseudonym
        fake_val = self.mapping_registry.get_or_create(original, entity_type, generate_fake)
        return fake_val

    def _generate_fake_email(self, original: str) -> str:
        """Generates a realistic email using example.com domains."""
        if "@" in original:
            fake_name = self.fake.name().lower().replace(" ", ".")
            return f"{fake_name}@example.com"
        return self.fake.email()

    def _generate_fake_phone(self, original: str) -> str:
        """
        Generates a fake phone number while preserving original formatting structure.
        E.g. +91 98765-43210 -> +91 30491-09823
        """
        digits_replaced = []
        for char in original:
            if char.isdigit():
                digits_replaced.append(str(self.fake.random_digit()))
            else:
                digits_replaced.append(char)
        return "".join(digits_replaced)

    def _generate_fake_dob(self, original: str) -> str:
        """
        Parses original DOB layout format and yields a fake DOB in the same formatting style.
        """
        formats = ["%d-%m-%Y", "%m/%d/%Y", "%Y-%m-%d", "%d/%m/%Y", "%d-%m-%y", "%m-%d-%Y"]
        detected_format = None
        for fmt in formats:
            try:
                datetime.strptime(original.strip(), fmt)
                detected_format = fmt
                break
            except ValueError:
                continue

        fake_dob = self.fake.date_of_birth(minimum_age=18, maximum_age=90)
        if detected_format:
            return fake_dob.strftime(detected_format)
        return fake_dob.strftime("%Y-%m-%d")
