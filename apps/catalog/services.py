"""Catalog services for DZ-StageTrack.

Business logic for catalog app.
"""

import csv
import io
import json
from typing import Any

from django.db import transaction
from django.db.models import ProtectedError

from apps.catalog.models import Skill, Specialty, University, normalize_skill_name
from apps.catalog.repositories import (
    SkillRepository,
    SpecialtyRepository,
    UniversityRepository,
)
from apps.core.exceptions import DuplicateEntry


class UniversityService:
    """Service for University operations."""

    @staticmethod
    def create(
        name: str, code: str, wilaya: str, is_partner: bool = False
    ) -> University:
        """Create a new university.

        Args:
            name: University name
            code: University code
            wilaya: Wilaya
            is_partner: Whether it's a partner university

        Returns:
            Created University instance

        Raises:
            DuplicateEntry: If code or name already exists
        """
        code = code.strip().upper()
        name = name.strip()

        if UniversityRepository.code_exists(code):
            raise DuplicateEntry(details={"code": code})
        if UniversityRepository.name_exists(name):
            raise DuplicateEntry(details={"name": name})

        return UniversityRepository.create(
            name=name,
            code=code,
            wilaya=wilaya.strip(),
            is_partner=is_partner,
        )

    @staticmethod
    def update(university: University, **fields) -> University:
        """Update a university.

        Args:
            university: University instance to update
            **fields: Fields to update

        Returns:
            Updated University instance

        Raises:
            DuplicateEntry: If code or name conflicts with another university
        """
        if "code" in fields:
            code = fields["code"].strip().upper()
            if code != university.code and UniversityRepository.code_exists(code):
                raise DuplicateEntry(details={"code": code})
            fields["code"] = code

        if "name" in fields:
            name = fields["name"].strip()
            if name != university.name and UniversityRepository.name_exists(name):
                raise DuplicateEntry(details={"name": name})
            fields["name"] = name

        if "wilaya" in fields:
            fields["wilaya"] = fields["wilaya"].strip()

        return UniversityRepository.update(university, **fields)

    @staticmethod
    def delete(university: University) -> None:
        """Delete a university.

        Args:
            university: University instance to delete

        Raises:
            ProtectedError: If university is referenced by other records
        """
        try:
            UniversityRepository.delete(university)
        except ProtectedError as e:
            raise e


class SpecialtyService:
    """Service for Specialty operations."""

    @staticmethod
    def create(name: str, code: str, domain: str) -> Specialty:
        """Create a new specialty."""
        code = code.strip().upper()
        name = name.strip()

        if SpecialtyRepository.code_exists(code):
            raise DuplicateEntry(details={"code": code})
        if SpecialtyRepository.name_exists(name):
            raise DuplicateEntry(details={"name": name})

        return SpecialtyRepository.create(name=name, code=code, domain=domain.strip())

    @staticmethod
    def update(specialty: Specialty, **fields) -> Specialty:
        """Update a specialty."""
        if "code" in fields:
            code = fields["code"].strip().upper()
            if code != specialty.code and SpecialtyRepository.code_exists(code):
                raise DuplicateEntry(details={"code": code})
            fields["code"] = code

        if "name" in fields:
            name = fields["name"].strip()
            if name != specialty.name and SpecialtyRepository.name_exists(name):
                raise DuplicateEntry(details={"name": name})
            fields["name"] = name

        if "domain" in fields:
            fields["domain"] = fields["domain"].strip()

        return SpecialtyRepository.update(specialty, **fields)

    @staticmethod
    def delete(specialty: Specialty) -> None:
        """Delete a specialty."""
        try:
            SpecialtyRepository.delete(specialty)
        except ProtectedError as e:
            raise e


class SkillService:
    """Service for Skill operations."""

    @staticmethod
    def create(name: str, category: str, points: int) -> Skill:
        """Create a new skill.

        Args:
            name: Skill name
            category: Skill category
            points: Skill points (1-100)

        Returns:
            Created Skill instance

        Raises:
            DuplicateEntry: If name or slug already exists
        """
        name = name.strip()
        slug = normalize_skill_name(name)

        if SkillRepository.name_exists(name):
            raise DuplicateEntry(details={"name": name})
        if SkillRepository.slug_exists(slug):
            raise DuplicateEntry(details={"slug": slug})

        return SkillRepository.create(
            name=name, category=category.strip(), points=points, slug=slug
        )

    @staticmethod
    def update(skill: Skill, **fields) -> Skill:
        """Update a skill."""
        if "name" in fields:
            name = fields["name"].strip()
            if name != skill.name:
                if SkillRepository.name_exists(name):
                    raise DuplicateEntry(details={"name": name})
                # Update slug if name changed
                new_slug = normalize_skill_name(name)
                if SkillRepository.slug_exists(new_slug):
                    raise DuplicateEntry(details={"slug": new_slug})
                fields["name"] = name
                fields["slug"] = new_slug

        if "category" in fields:
            fields["category"] = fields["category"].strip()

        return SkillRepository.update(skill, **fields)

    @staticmethod
    def delete(skill: Skill) -> None:
        """Delete a skill."""
        try:
            SkillRepository.delete(skill)
        except ProtectedError as e:
            raise e


class CatalogImportService:
    """Service for importing catalog data from CSV/JSON files."""

    MAX_FILE_SIZE = 1024 * 1024  # 1 MB

    # Required columns for each import type
    REQUIRED_COLUMNS = {
        "universities": ["code", "name", "wilaya"],
        "specialties": ["code", "name", "domain"],
        "skills": ["name", "category", "points"],
    }

    # Optional columns for each import type
    OPTIONAL_COLUMNS = {
        "universities": ["is_partner"],
        "specialties": [],
        "skills": [],
    }

    @classmethod
    def validate_file(cls, file_content: bytes, file_type: str) -> None:
        """Validate file size and type.

        Args:
            file_content: File content as bytes
            file_type: Import type (universities, specialties, skills)

        Raises:
            ValueError: If file is too large or type is invalid
        """
        if len(file_content) > cls.MAX_FILE_SIZE:
            raise ValueError("File size exceeds 1 MB limit.")

        if file_type not in cls.REQUIRED_COLUMNS:
            raise ValueError(f"Unknown import type: {file_type}")

    @classmethod
    def parse_file(cls, file_content: bytes, filename: str) -> list[dict[str, Any]]:
        """Parse CSV or JSON file.

        Args:
            file_content: File content as bytes
            filename: Original filename for extension detection

        Returns:
            List of row dictionaries

        Raises:
            ValueError: If file format is unsupported or parsing fails
        """
        # Handle Excel BOM (UTF-8 with BOM)
        if file_content.startswith(b"\xef\xbb\xbf"):
            file_content = file_content[3:]

        ext = filename.lower().split(".")[-1] if "." in filename else ""

        if ext == "csv":
            return cls._parse_csv(file_content)
        elif ext == "json":
            return cls._parse_json(file_content)
        else:
            raise ValueError("Unsupported file format. Use .csv or .json")

    @classmethod
    def _parse_csv(cls, content: bytes) -> list[dict[str, Any]]:
        """Parse CSV content."""
        text = content.decode("utf-8")
        reader = csv.DictReader(io.StringIO(text))
        rows = list(reader)

        # Strip whitespace from all values
        for row in rows:
            for key, value in row.items():
                if isinstance(value, str):
                    row[key] = value.strip()

        return rows

    @classmethod
    def _parse_json(cls, content: bytes) -> list[dict[str, Any]]:
        """Parse JSON content."""
        text = content.decode("utf-8")
        data = json.loads(text)

        if not isinstance(data, list):
            raise ValueError("JSON must be a list of objects.")

        # Strip whitespace from string values
        for row in data:
            for key, value in row.items():
                if isinstance(value, str):
                    row[key] = value.strip()

        return data

    @classmethod
    def validate_rows(cls, rows: list[dict[str, Any]], file_type: str) -> list[str]:
        """Validate all rows for a given import type.

        Args:
            rows: List of row dictionaries
            file_type: Import type

        Returns:
            List of error messages (empty if valid)
        """
        errors = []
        required = cls.REQUIRED_COLUMNS[file_type]
        seen_keys = set()

        for i, row in enumerate(rows, start=1):
            row_num = i

            # Check required columns
            for col in required:
                if col not in row or not row[col]:
                    errors.append(f"Row {row_num}: missing required field '{col}'")

            # Check for duplicate keys within the file
            if file_type in ("universities", "specialties"):
                key = row.get("code", "").strip().upper()
                key_type = "code"
            else:  # skills
                name = row.get("name", "").strip()
                key = normalize_skill_name(name)
                key_type = "name/slug"

            if key:
                if key in seen_keys:
                    errors.append(
                        f"Row {row_num}: duplicate {key_type} '{key}' in file"
                    )
                seen_keys.add(key)

            # Validate points for skills
            if file_type == "skills" and "points" in row:
                try:
                    points = int(row["points"])
                    if not 1 <= points <= 100:
                        errors.append(
                            f"Row {row_num}: points must be between 1 and 100, "
                            f"got {points}"
                        )
                except (ValueError, TypeError):
                    errors.append(f"Row {row_num}: points must be an integer")

        return errors

    @classmethod
    @transaction.atomic
    def import_data(
        cls, file_content: bytes, filename: str, file_type: str
    ) -> dict[str, int]:
        """Import catalog data from file.

        Args:
            file_content: File content as bytes
            filename: Original filename
            file_type: Import type (universities, specialties, skills)

        Returns:
            Dictionary with created and updated counts

        Raises:
            ValueError: If validation fails
        """
        cls.validate_file(file_content, file_type)
        rows = cls.parse_file(file_content, filename)
        errors = cls.validate_rows(rows, file_type)

        if errors:
            raise ValueError("\n".join(errors))

        created = 0
        updated = 0

        if file_type == "universities":
            for row in rows:
                _, was_created = UniversityRepository.upsert(
                    code=row["code"],
                    name=row["name"],
                    wilaya=row["wilaya"],
                    is_partner=row.get("is_partner", "").lower()
                    in ("true", "1", "yes"),
                )
                if was_created:
                    created += 1
                else:
                    updated += 1

        elif file_type == "specialties":
            for row in rows:
                _, was_created = SpecialtyRepository.upsert(
                    code=row["code"],
                    name=row["name"],
                    domain=row["domain"],
                )
                if was_created:
                    created += 1
                else:
                    updated += 1

        elif file_type == "skills":
            for row in rows:
                _, was_created = SkillRepository.upsert(
                    name=row["name"],
                    category=row["category"],
                    points=int(row["points"]),
                )
                if was_created:
                    created += 1
                else:
                    updated += 1

        return {"created": created, "updated": updated, "total": len(rows)}
