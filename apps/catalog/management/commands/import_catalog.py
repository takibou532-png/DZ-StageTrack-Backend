"""Import catalog data management command."""

from django.core.management.base import BaseCommand, CommandError

from apps.catalog.services import CatalogImportService


class Command(BaseCommand):
    """Import catalog data from CSV or JSON file."""

    help = "Import universities, specialties, or skills from a CSV/JSON file"

    def add_arguments(self, parser):
        parser.add_argument(
            "type",
            choices=["universities", "specialties", "skills"],
            help="Type of data to import",
        )
        parser.add_argument(
            "path",
            help="Path to the CSV or JSON file",
        )

    def handle(self, *args, **options):
        import_type = options["type"]
        file_path = options["path"]

        try:
            with open(file_path, "rb") as f:
                file_content = f.read()
        except FileNotFoundError:
            raise CommandError(f"File not found: {file_path}") from None
        except OSError as e:
            raise CommandError(f"Error reading file: {e}") from None

        try:
            result = CatalogImportService.import_data(
                file_content=file_content,
                filename=file_path,
                file_type=import_type,
            )
        except ValueError as e:
            raise CommandError(str(e)) from None

        self.stdout.write(
            self.style.SUCCESS(
                f"Import completed: {result['created']} created, "
                f"{result['updated']} updated, {result['total']} total rows"
            )
        )
