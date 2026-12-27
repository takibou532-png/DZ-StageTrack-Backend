"""Catalog repositories for DZ-StageTrack.

All ORM queries for catalog app.
"""

from django.db.models import Q, QuerySet

from apps.catalog.models import Skill, Specialty, University


class UniversityRepository:
    """Repository for University model operations."""

    @staticmethod
    def get_queryset() -> QuerySet:
        """Get base queryset for universities."""
        return University.objects.all()

    @staticmethod
    def list(
        search: str | None = None,
        wilaya: str | None = None,
    ) -> QuerySet:
        """List universities with optional filters.

        Args:
            search: Search term for name or code
            wilaya: Filter by wilaya

        Returns:
            Filtered and ordered queryset
        """
        queryset = UniversityRepository.get_queryset()

        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) | Q(code__icontains=search)
            )

        if wilaya:
            queryset = queryset.filter(wilaya__icontains=wilaya)

        return queryset.order_by("name")

    @staticmethod
    def get_by_id(university_id: str) -> University | None:
        """Get university by UUID.

        Args:
            university_id: UUID string

        Returns:
            University instance or None
        """
        try:
            return University.objects.get(id=university_id)
        except University.DoesNotExist:
            return None

    @staticmethod
    def get_by_code(code: str) -> University | None:
        """Get university by code (case-insensitive).

        Args:
            code: University code

        Returns:
            University instance or None
        """
        try:
            return University.objects.get(code__iexact=code.strip().upper())
        except University.DoesNotExist:
            return None

    @staticmethod
    def code_exists(code: str) -> bool:
        """Check if university code exists (case-insensitive)."""
        return University.objects.filter(code__iexact=code.strip().upper()).exists()

    @staticmethod
    def name_exists(name: str) -> bool:
        """Check if university name exists (case-insensitive)."""
        return University.objects.filter(name__iexact=name.strip()).exists()

    @staticmethod
    def create(
        name: str,
        code: str,
        wilaya: str,
        is_partner: bool = False,
    ) -> University:
        """Create a new university.

        Args:
            name: University name
            code: University code (will be uppercased)
            wilaya: Wilaya
            is_partner: Whether it's a partner university

        Returns:
            Created University instance
        """
        return University.objects.create(
            name=name.strip(),
            code=code.strip().upper(),
            wilaya=wilaya.strip(),
            is_partner=is_partner,
        )

    @staticmethod
    def update(university: University, **fields) -> University:
        """Update university fields.

        Args:
            university: University instance to update
            **fields: Fields to update

        Returns:
            Updated University instance
        """
        for field, value in fields.items():
            if field == "code" and value:
                value = value.strip().upper()
            elif field == "name" and value:
                value = value.strip()
            elif field == "wilaya" and value:
                value = value.strip()
            setattr(university, field, value)
        university.save()
        return university

    @staticmethod
    def delete(university: University) -> None:
        """Delete a university.

        Args:
            university: University instance to delete
        """
        university.delete()

    @staticmethod
    def upsert(
        code: str,
        name: str,
        wilaya: str,
        is_partner: bool = False,
    ) -> tuple[University, bool]:
        """Upsert university by code.

        Args:
            code: University code
            name: University name
            wilaya: Wilaya
            is_partner: Whether it's a partner

        Returns:
            Tuple of (University instance, created boolean)
        """
        code = code.strip().upper()
        university, created = University.objects.update_or_create(
            code=code,
            defaults={
                "name": name.strip(),
                "wilaya": wilaya.strip(),
                "is_partner": is_partner,
            },
        )
        return university, created


class SpecialtyRepository:
    """Repository for Specialty model operations."""

    @staticmethod
    def get_queryset() -> QuerySet:
        """Get base queryset for specialties."""
        return Specialty.objects.all()

    @staticmethod
    def list(
        search: str | None = None,
        domain: str | None = None,
    ) -> QuerySet:
        """List specialties with optional filters.

        Args:
            search: Search term for name or code
            domain: Filter by domain

        Returns:
            Filtered and ordered queryset
        """
        queryset = SpecialtyRepository.get_queryset()

        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) | Q(code__icontains=search)
            )

        if domain:
            queryset = queryset.filter(domain__icontains=domain)

        return queryset.order_by("name")

    @staticmethod
    def get_by_id(specialty_id: str) -> Specialty | None:
        """Get specialty by UUID."""
        try:
            return Specialty.objects.get(id=specialty_id)
        except Specialty.DoesNotExist:
            return None

    @staticmethod
    def get_by_code(code: str) -> Specialty | None:
        """Get specialty by code (case-insensitive)."""
        try:
            return Specialty.objects.get(code__iexact=code.strip().upper())
        except Specialty.DoesNotExist:
            return None

    @staticmethod
    def code_exists(code: str) -> bool:
        """Check if specialty code exists."""
        return Specialty.objects.filter(code__iexact=code.strip().upper()).exists()

    @staticmethod
    def name_exists(name: str) -> bool:
        """Check if specialty name exists."""
        return Specialty.objects.filter(name__iexact=name.strip()).exists()

    @staticmethod
    def create(
        name: str,
        code: str,
        domain: str,
    ) -> Specialty:
        """Create a new specialty."""
        return Specialty.objects.create(
            name=name.strip(),
            code=code.strip().upper(),
            domain=domain.strip(),
        )

    @staticmethod
    def update(specialty: Specialty, **fields) -> Specialty:
        """Update specialty fields."""
        for field, value in fields.items():
            if field == "code" and value:
                value = value.strip().upper()
            elif field in ("name", "domain") and value:
                value = value.strip()
            setattr(specialty, field, value)
        specialty.save()
        return specialty

    @staticmethod
    def delete(specialty: Specialty) -> None:
        """Delete a specialty."""
        specialty.delete()

    @staticmethod
    def upsert(
        code: str,
        name: str,
        domain: str,
    ) -> tuple[Specialty, bool]:
        """Upsert specialty by code."""
        code = code.strip().upper()
        specialty, created = Specialty.objects.update_or_create(
            code=code,
            defaults={
                "name": name.strip(),
                "domain": domain.strip(),
            },
        )
        return specialty, created


class SkillRepository:
    """Repository for Skill model operations."""

    @staticmethod
    def get_queryset() -> QuerySet:
        """Get base queryset for skills."""
        return Skill.objects.all()

    @staticmethod
    def list(
        search: str | None = None,
        category: str | None = None,
    ) -> QuerySet:
        """List skills with optional filters.

        Args:
            search: Search term for name or category
            category: Filter by category

        Returns:
            Filtered and ordered queryset
        """
        queryset = SkillRepository.get_queryset()

        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) | Q(category__icontains=search)
            )

        if category:
            queryset = queryset.filter(category__icontains=category)

        return queryset.order_by("name")

    @staticmethod
    def get_by_id(skill_id: str) -> Skill | None:
        """Get skill by UUID."""
        try:
            return Skill.objects.get(id=skill_id)
        except Skill.DoesNotExist:
            return None

    @staticmethod
    def get_by_slug(slug: str) -> Skill | None:
        """Get skill by slug."""
        try:
            return Skill.objects.get(slug=slug)
        except Skill.DoesNotExist:
            return None

    @staticmethod
    def slug_exists(slug: str) -> bool:
        """Check if skill slug exists."""
        return Skill.objects.filter(slug=slug).exists()

    @staticmethod
    def name_exists(name: str) -> bool:
        """Check if skill name exists (case-insensitive)."""
        return Skill.objects.filter(name__iexact=name.strip()).exists()

    @staticmethod
    def create(
        name: str,
        category: str,
        points: int,
        slug: str | None = None,
    ) -> Skill:
        """Create a new skill.

        Args:
            name: Skill name
            category: Skill category
            points: Skill points (1-100)
            slug: Optional slug (auto-generated if not provided)

        Returns:
            Created Skill instance
        """
        return Skill.objects.create(
            name=name.strip(),
            slug=slug or "",  # Will be auto-generated in save()
            category=category.strip(),
            points=points,
        )

    @staticmethod
    def update(skill: Skill, **fields) -> Skill:
        """Update skill fields."""
        for field, value in fields.items():
            if field in ("name", "category") and value:
                value = value.strip()
            setattr(skill, field, value)
        skill.save()
        return skill

    @staticmethod
    def delete(skill: Skill) -> None:
        """Delete a skill."""
        skill.delete()

    @staticmethod
    def upsert(
        name: str,
        category: str,
        points: int,
    ) -> tuple[Skill, bool]:
        """Upsert skill by slug (generated from name)."""
        from apps.catalog.models import normalize_skill_name

        slug = normalize_skill_name(name)
        skill, created = Skill.objects.update_or_create(
            slug=slug,
            defaults={
                "name": name.strip(),
                "category": category.strip(),
                "points": points,
            },
        )
        return skill, created
