import base64

from django.core.management.base import BaseCommand

from apps.tokens.infrastructure.jwt_codec import generate_private_key_pem


class Command(BaseCommand):
    help = "Generate an ES256 signing key and print it as a JWT_PRIVATE_KEY_B64 line."

    def handle(self, *args, **options):
        pem = generate_private_key_pem()
        self.stdout.write("JWT_PRIVATE_KEY_B64=" + base64.b64encode(pem.encode()).decode())
        self.stderr.write("Add the line above to your .env (never commit it).")
