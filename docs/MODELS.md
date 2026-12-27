# DZ-StageTrack — Data Models and Layers

> Scope: the Django models, database constraints/indexes, and object relations implemented in `apps/`.
> This document reflects the real code (model classes, migrations, and `manage.py` model metadata). It does not add fields or tables that are not in the codebase.
> API serialization differences (for example `StudentProfile.skills` being omitted from the API response, or `CompanyProfile.is_verified` not being exposed) are documented in `docs/API.md`; the database model still has those fields/relations.

## 1. Conventions

* **Framework:** Django ORM / Django REST Framework. Settings module used for metadata inspection: `config.settings.dev`.
* **Database-agnostic types** are shown as Django field types; the SQL type depends on the configured database backend.
* **All project models** inherit from `apps.core.models.BaseModel` (abstract), so every concrete model has:
  * `id` — `UUIDField(primary_key=True, default=uuid.uuid4, editable=False)`;
  * `created_at` — `DateTimeField(auto_now_add=True)`;
  * `updated_at` — `DateTimeField(auto_now=True)`.
  These three inherited fields are **not repeated** in every field table below.
* **`null` vs `blank`:** `null=True` means the database column accepts `NULL`; `blank=True` means Django/DRF validation allows an empty value. They are listed separately where they differ.
* **Default ordering:** `BaseModel.Meta.ordering = ["-created_at"]`. A concrete model's own `Meta.ordering` replaces it; if a model declares a `Meta` without `ordering` (as `Application` does), the abstract base's ordering is **not** inherited and the model has no default ordering. `ApplicationStatusHistory` declares no `Meta`, so it inherits `["-created_at"]`.
* **Django app configs:** `accounts`, `catalog`, `students`, `companies`, `offers`, `applications`, `integrations`; `matching` has no models. Third-party Django tables (admin `LogEntry`, SimpleJWT token-blacklist `OutstandingToken`/`BlacklistedToken`, auth `Group`/`Permission`) exist in the database but are outside the DZ-StageTrack domain model and are omitted from the ER diagram.
* **No custom table names** are set (`db_table` defaults to `<app>_<modelname lowercased>`); tables are listed per model.

---

## 2. Abstract base model

### 2.1 `apps.core.models.BaseModel`

| Field | Type | Options / constraints |
|---|---|---|
| `id` | `UUIDField` | `primary_key=True`, `default=uuid.uuid4`, `editable=False` |
| `created_at` | `DateTimeField` | `auto_now_add=True` |
| `updated_at` | `DateTimeField` | `auto_now=True` |

* `Meta`: `abstract = True`, `ordering = ["-created_at"]`.
* No table of its own.
* Concrete models add their own fields; `id` is generated in Python (UUID4) before insert.

---

## 3. Concrete models

### 3.1 Accounts — `apps.accounts.models`

#### `User`

* **Table:** `accounts_user`
* **Inheritance:** `AbstractBaseUser`, `PermissionsMixin`, `BaseModel`
* **Manager:** `UserManager` (`objects`)
* **Authentication config:** `USERNAME_FIELD = "email"`, `REQUIRED_FIELDS = ["role"]`
* **Inherited `BaseModel` fields:** `id`, `created_at`, `updated_at` (all concrete models below too).

| Field | Type | null | blank | Default | Constraints / notes |
|---|---|---:|---:|---|---|
| `email` | `EmailField` (`max_length=254`) | no | no | — | `unique=True`, `db_index=True`; `save()` strips and lowercases; `create_user()` also normalizes |
| `role` | `CharField(max_length=20)` | no | no | `student` | `choices`: `student`, `company`, `admin` (`UserRole`); `db_index=True` |
| `is_active` | `BooleanField` | no | no | `True` | Inactive users are rejected at login/refresh |
| `is_staff` | `BooleanField` | no | no | `False` | Django admin access flag; superusers get `True` |
| `password` | `CharField(max_length=128)` | no | no | — | From `AbstractBaseUser`; stores hashed password (`set_password`) |
| `last_login` | `DateTimeField` | yes | yes | `None` | From `AbstractBaseUser`; `UPDATE_LAST_LOGIN=False` so API login does not update it |
| `is_superuser` | `BooleanField` | no | no | `False` | From `PermissionsMixin` |
| `groups` | `ManyToManyField(auth.Group)` | — | yes | — | From `PermissionsMixin`; through auto table `accounts_user_groups` |
| `user_permissions` | `ManyToManyField(auth.Permission)` | — | yes | — | From `PermissionsMixin`; through auto table `accounts_user_user_permissions` |

* **Meta:** `ordering = ["-created_at"]`, `verbose_name = "user"`, `verbose_name_plural = "users"`.
* **Constraints/indexes:** no explicit `Meta.constraints`/`Meta.indexes`; unique index from `email`, index from `role`, PK `id`, FK indexes for M2M through tables.
* **Manager behavior (`UserManager`):**
  * `create_user(email, password, role="student", **extra_fields)`: raises `ValueError` if email or password is empty; normalizes email (`normalize_email` + `strip().lower()`); hashes password.
  * `create_superuser(email, password, **extra_fields)`: forces/checks `is_staff=True`, `is_superuser=True`, `role="admin"`. Only superusers get admin role; public registration cannot create admins.
  * `get_full_name()` / `get_short_name()` return `email`.

---

### 3.2 Catalog — `apps.catalog.models`

Helper function `normalize_skill_name(name)`:

* strips and collapses whitespace (`re.sub(r"\s+", " ", name.strip())`);
* replaces `"++"` → `"pp"` (`C++` → `cpp`), `"#"` → `"sharp"` (`C#` → `csharp`), leading `"."` → `"dot"` (`.NET` → `dotnet`);
* then applies Django `slugify`.

#### `University`

* **Table:** `catalog_university`

| Field | Type | null | blank | Default | Constraints / notes |
|---|---|---:|---:|---|---|
| `name` | `CharField(max_length=200)` | no | no | — | `unique=True`; also explicit unique constraint below |
| `code` | `CharField(max_length=20)` | no | no | — | `unique=True`; `save()` strips and uppercases |
| `wilaya` | `CharField(max_length=100)` | no | no | — | |
| `is_partner` | `BooleanField` | no | no | `False` | Partner institution flag |

* **Meta:** `ordering = ["name"]`; `verbose_name = "university"`.
* **Constraints/indexes:**
  * `UniqueConstraint(fields=["name"], name="unique_university_name_case_insensitive")` — note: fields are plain `["name"]` (not `Lower("name")`); the constraint name says "case_insensitive" but database collation determines case behavior.
  * Implicit indexes: PK `id`, unique indexes on `name` and `code`.

#### `Specialty`

* **Table:** `catalog_specialty`

| Field | Type | null | blank | Default | Constraints / notes |
|---|---|---:|---:|---|---|
| `name` | `CharField(max_length=200)` | no | no | — | `unique=True`; explicit unique constraint below |
| `code` | `CharField(max_length=20)` | no | no | — | `unique=True`; `save()` strips and uppercases |
| `domain` | `CharField(max_length=100)` | no | no | — | Academic domain |

* **Meta:** `ordering = ["name"]`; `verbose_name = "specialty"`.
* **Constraints/indexes:**
  * `UniqueConstraint(fields=["name"], name="unique_specialty_name_case_insensitive")` (plain field, same caveat as University).
  * Implicit indexes: PK `id`, unique indexes on `name` and `code`.

#### `Skill`

* **Table:** `catalog_skill`

| Field | Type | null | blank | Default | Constraints / notes |
|---|---|---:|---:|---|---|
| `name` | `CharField(max_length=200)` | no | no | — | `unique=True`; explicit unique constraint below |
| `slug` | `SlugField(max_length=220)` | no | no | — | `unique=True`, `db_index=True`; if empty on save, generated via `normalize_skill_name(name)` |
| `category` | `CharField(max_length=100)` | no | no | — | |
| `points` | `IntegerField` | no | no | — | Validators `MinValueValidator(1)`, `MaxValueValidator(100)`; DB check constraint below |

* **Meta:** `ordering = ["name"]`; `verbose_name = "skill"`.
* **Constraints/indexes:**
  * `CheckConstraint(condition=Q(points__gte=1) & Q(points__lte=100), name="skill_points_range", violation_error_message="Skill points must be between 1 and 100.")`
  * `UniqueConstraint(fields=["name"], name="unique_skill_name_case_insensitive")` (plain field).
  * Implicit indexes: PK `id`, unique indexes on `name`, unique+`db_index` on `slug`.

---

### 3.3 Students — `apps.students.models`

#### `StudentProfile`

* **Table:** `students_studentprofile`

| Field | Type | null | blank | Default | Constraints / notes |
|---|---|---:|---:|---|---|
| `user` | `OneToOneField(accounts.User)` | no | no | — | `on_delete=CASCADE`, `related_name="student_profile"`; unique index |
| `first_name` | `CharField(max_length=100)` | no | yes | `""` (implicit) | |
| `last_name` | `CharField(max_length=100)` | no | yes | `""` (implicit) | |
| `university` | `ForeignKey(catalog.University)` | yes | yes | `None` | `on_delete=PROTECT`, `related_name="students"`; `db_index` |
| `specialty` | `ForeignKey(catalog.Specialty)` | yes | yes | `None` | `on_delete=PROTECT`, `related_name="students"`; `db_index` |
| `level` | `CharField(max_length=20)` | no | yes | `""` (implicit) | Choices `L1`, `L2`, `L3`, `M1`, `M2`, `ING1`, `ING2`, `ING3`, `ING4`, `ING5`, `DOCTORATE` (`StudentProfile.Level`) |
| `graduation_year` | `IntegerField` | yes | yes | `None` | Validators `MinValueValidator(2000)`, `MaxValueValidator(2040)` |
| `phone` | `CharField(max_length=20)` | no | yes | `""` (implicit) | `RegexValidator(regex=r"^(\+213|0)[567]\d{8}$", message="Enter a valid Algerian mobile number.")` |
| `bio` | `TextField(max_length=1000)` | no | yes | `""` (implicit) | `max_length` is enforced by Django validation, not a DB text limit on all backends |
| `github_username` | `CharField(max_length=100)` | no | yes | `""` (implicit) | Stored by GitHub integration service (not model-level format validation) |
| `github_synced_at` | `DateTimeField` | yes | yes | `None` | Last successful GitHub 200 enrich (not updated on 304) |

* **Meta:** `ordering = ["user__email"]`; no explicit constraints/indexes beyond OneToOne unique and FK indexes.

#### `StudentSkill`

* **Table:** `students_studentskill` — association model between `StudentProfile` and `Skill`.

| Field | Type | null | blank | Default | Constraints / notes |
|---|---|---:|---:|---|---|
| `student` | `ForeignKey(students.StudentProfile)` | no | no | — | `on_delete=CASCADE`, `related_name="skills"`; `db_index` |
| `skill` | `ForeignKey(catalog.Skill)` | no | no | — | `on_delete=PROTECT`, `related_name="students"`; `db_index` |

* **Meta:** `ordering = ["skill__name"]`.
* **Constraints/indexes:** `UniqueConstraint(fields=["student", "skill"], name="unique_student_skill", violation_error_message="This skill is already added to the student.")`; plus FK indexes + PK.

#### `CVEducation`

* **Table:** `students_cveducation`

| Field | Type | null | blank | Default | Constraints / notes |
|---|---|---:|---:|---|---|
| `student` | `ForeignKey(students.StudentProfile)` | no | no | — | `on_delete=CASCADE`, `related_name="cv_educations"`; `db_index` |
| `institution` | `CharField(max_length=200)` | no | no | — | |
| `degree` | `CharField(max_length=200)` | no | no | — | |
| `field` | `CharField(max_length=200)` | no | no | — | |
| `start_date` | `DateField` | no | no | — | |
| `end_date` | `DateField` | yes | yes | `None` | Must be `>= start_date` when not null |
| `description` | `TextField` | no | yes | `""` (implicit) | |

* **Meta:** `ordering = ["-start_date"]`.
* **Constraints/indexes:** `CheckConstraint(check=Q(end_date__gte=F("start_date")) | Q(end_date__isnull=True), name="cv_education_date_order", violation_error_message="End date cannot be before start date.")`.

#### `CVExperience`

* **Table:** `students_cvexperience`

| Field | Type | null | blank | Default | Constraints / notes |
|---|---|---:|---:|---|---|
| `student` | `ForeignKey(students.StudentProfile)` | no | no | — | `on_delete=CASCADE`, `related_name="cv_experiences"`; `db_index` |
| `title` | `CharField(max_length=200)` | no | no | — | |
| `organization` | `CharField(max_length=200)` | no | no | — | |
| `start_date` | `DateField` | no | no | — | |
| `end_date` | `DateField` | yes | yes | `None` | Must be `>= start_date` when not null |
| `description` | `TextField` | no | yes | `""` (implicit) | |

* **Meta:** `ordering = ["-start_date"]`.
* **Constraints/indexes:** `CheckConstraint(check=Q(end_date__gte=F("start_date")) | Q(end_date__isnull=True), name="cv_experience_date_order", violation_error_message="End date cannot be before start date.")`.

#### `CVProject`

* **Table:** `students_cvproject`

| Field | Type | null | blank | Default | Constraints / notes |
|---|---|---:|---:|---|---|
| `student` | `ForeignKey(students.StudentProfile)` | no | no | — | `on_delete=CASCADE`, `related_name="cv_projects"`; `db_index` |
| `title` | `CharField(max_length=200)` | no | no | — | |
| `description` | `TextField` | no | no | — | Required (not blank) |
| `url` | `URLField` (`max_length=200`) | no | yes | `""` (implicit) | `URLValidator` + max-length 200 when non-empty |

* **Meta:** `ordering = ["-created_at"]`; no explicit extra constraints.

#### `CVLanguage`

* **Table:** `students_cvlanguage`

| Field | Type | null | blank | Default | Constraints / notes |
|---|---|---:|---:|---|---|
| `student` | `ForeignKey(students.StudentProfile)` | no | no | — | `on_delete=CASCADE`, `related_name="cv_languages"`; `db_index` |
| `name` | `CharField(max_length=100)` | no | no | — | Unique per student (see constraints) |
| `level` | `CharField(max_length=10)` | no | no | — | Choices `A1`, `A2`, `B1`, `B2`, `C1`, `C2`, `NATIVE` (`CVLanguage.Level`) |

* **Meta:** `ordering = ["name"]`.
* **Constraints/indexes:**
  * `UniqueConstraint(fields=["student", "name"], name="unique_student_language", violation_error_message="This language is already added.")`
  * `UniqueConstraint(Lower("name"), "student", name="unique_student_language_case_insensitive", violation_error_message="This language is already added.")` — expression unique constraint; enforces case-insensitive language name per student.

---

### 3.4 Companies — `apps.companies.models`

#### `CompanyProfile`

* **Table:** `companies_companyprofile`

| Field | Type | null | blank | Default | Constraints / notes |
|---|---|---:|---:|---|---|
| `user` | `OneToOneField(accounts.User)` | no | no | — | `on_delete=CASCADE`, `related_name="company_profile"`; unique index |
| `name` | `CharField(max_length=200)` | no | yes | `""` (implicit) | |
| `sector` | `CharField(max_length=200)` | no | yes | `""` (implicit) | |
| `wilaya` | `CharField(max_length=100)` | no | yes | `""` (implicit) | |
| `description` | `TextField` | no | yes | `""` (implicit) | |
| `website` | `URLField` (`max_length=200`) | no | yes | `""` (implicit) | Validators: `URLValidator`, max length 200 |
| `logo_url` | `URLField` (`max_length=200`) | no | yes | `""` (implicit) | Validators: `URLValidator`, max length 200; external URL, no file upload |
| `is_verified` | `BooleanField` | no | no | `False` | Admin-only flag; **not exposed or used by any API serializer** |

* **Meta:** `ordering = ["name"]`; no explicit `Meta.constraints`/`Meta.indexes` beyond the OneToOne unique.

---

### 3.5 Offers — `apps.offers.models`

#### `InternshipOffer`

* **Table:** `offers_internshipoffer`

| Field | Type | null | blank | Default | Constraints / notes |
|---|---|---:|---:|---|---|
| `company` | `ForeignKey(companies.CompanyProfile)` | no | no | — | `on_delete=CASCADE`, `related_name="offers"`; `db_index` |
| `title` | `CharField(max_length=200)` | no | no | — | |
| `description` | `TextField` | no | no | — | Required (not blank) |
| `type` | `CharField(max_length=10)` | no | no | — | Choices `STAGE`, `PFE` (`InternshipOffer.Type`) |
| `duration_months` | `IntegerField` | no | no | — | Validators `MinValueValidator(1)`, `MaxValueValidator(12)` (validation only; no DB CheckConstraint) |
| `wilaya` | `CharField(max_length=100)` | no | no | — | |
| `is_remote` | `BooleanField` | no | no | `False` | |
| `deadline` | `DateField` | no | no | — | Publish requires `deadline >= today` |
| `status` | `CharField(max_length=20)` | no | no | `DRAFT` | Choices `DRAFT`, `PUBLISHED`, `CLOSED` (`InternshipOffer.Status`) |
| `is_restricted` | `BooleanField` | no | no | `False` | When true, students not in `allowed_universities` cannot see/apply |

* **Meta:** `ordering = ["-created_at"]`.
* **Explicit indexes:**
  * `Index(fields=["status", "deadline"], name="offer_status_deadline_idx")`
  * `Index(fields=["company"], name="offer_company_idx")`
* **No explicit check constraints** for `type`, `status`, or `duration_months`; those choices/validators are enforced at application/serializer level, not by DB constraints.

#### `OfferSkill`

* **Table:** `offers_offerskill` — association model between `InternshipOffer` and `Skill`.

| Field | Type | null | blank | Default | Constraints / notes |
|---|---|---:|---:|---|---|
| `offer` | `ForeignKey(offers.InternshipOffer)` | no | no | — | `on_delete=CASCADE`, `related_name="offer_skills"`; `db_index` |
| `skill` | `ForeignKey(catalog.Skill)` | no | no | — | `on_delete=PROTECT`, `related_name="offer_skills"`; `db_index` |

* **Meta:** `ordering = ["skill__name"]`.
* **Constraints/indexes:** `UniqueConstraint(fields=["offer", "skill"], name="unique_offer_skill", violation_error_message="This skill is already required for this offer.")`.

#### `OfferAllowedUniversity`

* **Table:** `offers_offeralloweduniversity` — association model between `InternshipOffer` and `University`.

| Field | Type | null | blank | Default | Constraints / notes |
|---|---|---:|---:|---|---|
| `offer` | `ForeignKey(offers.InternshipOffer)` | no | no | — | `on_delete=CASCADE`, `related_name="allowed_universities"`; `db_index` |
| `university` | `ForeignKey(catalog.University)` | no | no | — | `on_delete=PROTECT`, `related_name="allowed_offers"`; `db_index` |

* **Meta:** `ordering = ["university__name"]`.
* **Constraints/indexes:** `UniqueConstraint(fields=["offer", "university"], name="unique_offer_allowed_university", violation_error_message="This university is already allowed for this offer.")`.

---

### 3.6 Applications — `apps.applications.models`

#### `Application`

* **Table:** `applications_application`
* **Status choices (`ApplicationStatus`):** `RECEIVED`, `IN_REVIEW`, `INTERVIEW`, `ACCEPTED`, `REJECTED`.
* **Transition table (`TRANSITIONS`):**
  * `RECEIVED → [IN_REVIEW, REJECTED]`
  * `IN_REVIEW → [INTERVIEW, REJECTED]`
  * `INTERVIEW → [ACCEPTED, REJECTED]`
  * `ACCEPTED → []`
  * `REJECTED → []`

| Field | Type | null | blank | Default | Constraints / notes |
|---|---|---:|---:|---|---|
| `student` | `ForeignKey(accounts.User)` | no | no | — | `on_delete=CASCADE`, `related_name="applications"`; `db_index`; role student is enforced by API, not by DB |
| `offer` | `ForeignKey(offers.InternshipOffer)` | no | no | — | `on_delete=PROTECT`, `related_name="applications"`; `db_index` |
| `status` | `CharField(max_length=20)` | no | no | `RECEIVED` | Choices above |
| `match_score` | `DecimalField(max_digits=5, decimal_places=2)` | yes | yes | `None` | Stored snapshot of match score at apply time; range 0.00–100.00 in practice; max 999.99 by field |
| `cover_letter` | `TextField(max_length=3000)` | no | yes | `""` (implicit) | `max_length` is a validation rule; API apply view currently bypasses serializer (see API.md §7) |

* **Meta:** `constraints = [UniqueConstraint(fields=["student", "offer"], name="unique_student_offer")]`; **no `ordering`** (so queries have no model-level default order; API lists set explicit ordering).
* **Method:** `can_transition_to(status: str) -> bool` returns `status in TRANSITIONS.get(self.status, [])`.

#### `ApplicationStatusHistory`

* **Table:** `applications_applicationstatushistory`

| Field | Type | null | blank | Default | Constraints / notes |
|---|---|---:|---:|---|---|
| `application` | `ForeignKey(applications.Application)` | no | no | — | `on_delete=CASCADE`, `related_name="history"`; `db_index` |
| `from_status` | `CharField(max_length=20)` | no | yes | `""` | Empty for the initial creation row |
| `to_status` | `CharField(max_length=20)` | no | no | — | No `choices` at model field level |
| `changed_by` | `ForeignKey(accounts.User)` | no | no | — | `on_delete=PROTECT`, **no `related_name`** (reverse accessor `applicationstatushistory_set`); `db_index` |
| `note` | `TextField` | no | yes | `""` (implicit) | |

* **Meta:** none declared → inherits `BaseModel.Meta.ordering = ["-created_at"]` (newest first). No explicit constraints/indexes beyond FKs/PK.

---

### 3.7 Integrations — `apps.integrations.models`

#### `GithubSnapshot`

* **Table:** `integrations_githubsnapshot`

| Field | Type | null | blank | Default | Constraints / notes |
|---|---|---:|---:|---|---|
| `student` | `OneToOneField(students.StudentProfile)` | no | no | — | `on_delete=CASCADE`, `related_name="github_snapshot"`; unique index |
| `repos` | `JSONField` | no | no | `list` (empty list) | Normalized repo objects (see API.md §2.10) |
| `top_languages` | `JSONField` | no | no | `list` (empty list) | `[{"language": ..., "count": ...}]` |
| `fetched_at` | `DateTimeField` | no | no | — | Cache timestamp; updated on 200 and 304 |
| `etag` | `CharField(max_length=255)` | no | yes | `""` | Stored for `If-None-Match` conditional requests |

* **Meta:** `ordering = ["-fetched_at"]`; no explicit extra constraints/indexes beyond the OneToOne unique.

---

## 4. Constraints, indexes, and ordering summary

### 4.1 Explicit constraints

| Model | Constraint | Type | Definition / effect |
|---|---|---|---|
| `University` | `unique_university_name_case_insensitive` | `UniqueConstraint` | `fields=["name"]` (plain field; not an expression) |
| `Specialty` | `unique_specialty_name_case_insensitive` | `UniqueConstraint` | `fields=["name"]` (plain field) |
| `Skill` | `skill_points_range` | `CheckConstraint` | `points >= 1 AND points <= 100` |
| `Skill` | `unique_skill_name_case_insensitive` | `UniqueConstraint` | `fields=["name"]` (plain field) |
| `StudentSkill` | `unique_student_skill` | `UniqueConstraint` | `fields=["student", "skill"]` |
| `CVEducation` | `cv_education_date_order` | `CheckConstraint` | `end_date >= start_date OR end_date IS NULL` |
| `CVExperience` | `cv_experience_date_order` | `CheckConstraint` | `end_date >= start_date OR end_date IS NULL` |
| `CVLanguage` | `unique_student_language` | `UniqueConstraint` | `fields=["student", "name"]` |
| `CVLanguage` | `unique_student_language_case_insensitive` | `UniqueConstraint` | `Lower("name"), "student"` |
| `OfferSkill` | `unique_offer_skill` | `UniqueConstraint` | `fields=["offer", "skill"]` |
| `OfferAllowedUniversity` | `unique_offer_allowed_university` | `UniqueConstraint` | `fields=["offer", "university"]` |
| `Application` | `unique_student_offer` | `UniqueConstraint` | `fields=["student", "offer"]` |

### 4.2 Explicit indexes

| Model | Index name | Fields |
|---|---|---|
| `InternshipOffer` | `offer_status_deadline_idx` | `["status", "deadline"]` |
| `InternshipOffer` | `offer_company_idx` | `["company"]` |

### 4.3 Implicit database indexes

In addition to the explicit entries above, the ORM creates indexes for:

* every primary key (`id` UUID) — all 17 concrete models;
* every field with `unique=True`: `User.email`, `University.name`, `University.code`, `Specialty.name`, `Specialty.code`, `Skill.name`, `Skill.slug`, `StudentProfile.user`, `CompanyProfile.user`, `GithubSnapshot.student`; the explicit unique constraints also create unique indexes;
* every `ForeignKey`/`OneToOneField` column with `db_index=True` (Django default for FK/OneToOne): `StudentProfile.university`, `StudentProfile.specialty`; `StudentSkill.student`, `StudentSkill.skill`; `CVEducation.student`; `CVExperience.student`; `CVProject.student`; `CVLanguage.student`; `InternshipOffer.company`; `OfferSkill.offer`, `OfferSkill.skill`; `OfferAllowedUniversity.offer`, `OfferAllowedUniversity.university`; `Application.student`, `Application.offer`; `ApplicationStatusHistory.application`, `ApplicationStatusHistory.changed_by`; plus `User.role` (`db_index=True`) and `Skill.slug` (`db_index=True` alongside unique);
* auto-created M2M through tables `accounts_user_groups` and `accounts_user_user_permissions` with unique constraints on `(user, group)` / `(user, permission)`.

### 4.4 Default ordering per model

| Model | `Meta.ordering` | Notes |
|---|---|---|
| `User` | `["-created_at"]` | newest first |
| `University` | `["name"]` | ascending |
| `Specialty` | `["name"]` | ascending |
| `Skill` | `["name"]` | ascending |
| `StudentProfile` | `["user__email"]` | by related user's email |
| `StudentSkill` | `["skill__name"]` | by related skill's name |
| `CVEducation` | `["-start_date"]` | newest start date first |
| `CVExperience` | `["-start_date"]` | newest start date first |
| `CVProject` | `["-created_at"]` | newest first |
| `CVLanguage` | `["name"]` | ascending |
| `CompanyProfile` | `["name"]` | ascending |
| `InternshipOffer` | `["-created_at"]` | newest first |
| `OfferSkill` | `["skill__name"]` | by related skill's name |
| `OfferAllowedUniversity` | `["university__name"]` | by related university's name |
| `Application` | *(none)* | `Meta` declared constraints without ordering; abstract ordering not inherited |
| `ApplicationStatusHistory` | `["-created_at"]` | inherited from `BaseModel` (no own `Meta`) |
| `GithubSnapshot` | `["-fetched_at"]` | newest fetched first |

---

## 5. Relations

Cardinality is written from the **source model** perspective. `on_delete` is the Django `on_delete` on the foreign key; it governs what happens when the **referenced parent** is deleted.

| # | Source model | Field | Target model | Cardinality | on_delete | related_name / reverse | Nullable? |
|---:|---|---|---|---|---|---|---|
| 1 | `StudentProfile` | `user` | `User` | 1 User — 0..1 StudentProfile | `CASCADE` | `student_profile` | no |
| 2 | `CompanyProfile` | `user` | `User` | 1 User — 0..1 CompanyProfile | `CASCADE` | `company_profile` | no |
| 3 | `Application` | `student` | `User` | 1 User — 0..* Application | `CASCADE` | `applications` | no |
| 4 | `ApplicationStatusHistory` | `changed_by` | `User` | 1 User — 0..* History | `PROTECT` | none (`applicationstatushistory_set`) | no |
| 5 | `StudentProfile` | `university` | `University` | 0..1 University — 0..* StudentProfile | `PROTECT` | `students` | yes |
| 6 | `StudentProfile` | `specialty` | `Specialty` | 0..1 Specialty — 0..* StudentProfile | `PROTECT` | `students` | yes |
| 7 | `StudentSkill` | `student` | `StudentProfile` | 1 StudentProfile — 0..* StudentSkill | `CASCADE` | `skills` | no |
| 8 | `StudentSkill` | `skill` | `Skill` | 1 Skill — 0..* StudentSkill | `PROTECT` | `students` | no |
| 9 | `CVEducation` | `student` | `StudentProfile` | 1 StudentProfile — 0..* CVEducation | `CASCADE` | `cv_educations` | no |
| 10 | `CVExperience` | `student` | `StudentProfile` | 1 StudentProfile — 0..* CVExperience | `CASCADE` | `cv_experiences` | no |
| 11 | `CVProject` | `student` | `StudentProfile` | 1 StudentProfile — 0..* CVProject | `CASCADE` | `cv_projects` | no |
| 12 | `CVLanguage` | `student` | `StudentProfile` | 1 StudentProfile — 0..* CVLanguage | `CASCADE` | `cv_languages` | no |
| 13 | `GithubSnapshot` | `student` | `StudentProfile` | 1 StudentProfile — 0..1 GithubSnapshot | `CASCADE` | `github_snapshot` | no |
| 14 | `InternshipOffer` | `company` | `CompanyProfile` | 1 CompanyProfile — 0..* InternshipOffer | `CASCADE` | `offers` | no |
| 15 | `OfferSkill` | `offer` | `InternshipOffer` | 1 InternshipOffer — 0..* OfferSkill | `CASCADE` | `offer_skills` | no |
| 16 | `OfferSkill` | `skill` | `Skill` | 1 Skill — 0..* OfferSkill | `PROTECT` | `offer_skills` | no |
| 17 | `OfferAllowedUniversity` | `offer` | `InternshipOffer` | 1 InternshipOffer — 0..* OfferAllowedUniversity | `CASCADE` | `allowed_universities` | no |
| 18 | `OfferAllowedUniversity` | `university` | `University` | 1 University — 0..* OfferAllowedUniversity | `PROTECT` | `allowed_offers` | no |
| 19 | `Application` | `offer` | `InternshipOffer` | 1 InternshipOffer — 0..* Application | `PROTECT` | `applications` | no |
| 20 | `ApplicationStatusHistory` | `application` | `Application` | 1 Application — 0..* History | `CASCADE` | `history` | no |
| 21 | `User` | `groups` | `auth.Group` | M:N | (Django M2M) | `user_set` | — |
| 22 | `User` | `user_permissions` | `auth.Permission` | M:N | (Django M2M) | `user_set` | — |

**Many-to-many via explicit through models (already covered as two 1:N relations):**

* `StudentProfile` ↔ `Skill` through `StudentSkill` (`unique_student_skill`).
* `InternshipOffer` ↔ `Skill` through `OfferSkill` (`unique_offer_skill`).
* `InternshipOffer` ↔ `University` through `OfferAllowedUniversity` (`unique_offer_allowed_university`).

**Deletion implications worth noting:**

* Deleting a `User` cascades to their `StudentProfile`/`CompanyProfile` (which in turn cascades to skills/CV/GitHub snapshot/offers), and cascades to `Application` rows where the user is the student; it is **blocked** (`PROTECT`) if the user is referenced as `ApplicationStatusHistory.changed_by`.
* Deleting a `Skill` is blocked (`PROTECT`) while referenced by `StudentSkill` or `OfferSkill`; this is surfaced by the API as `409 resource_in_use`.
* Deleting a `University`/`Specialty` is blocked (`PROTECT`) while referenced by `StudentProfile` (and `University` by `OfferAllowedUniversity`).
* Deleting an `InternshipOffer` is blocked (`PROTECT`) if any `Application` references it; deleting a `CompanyProfile` cascades to its `InternshipOffer` rows (which may then be blocked by applications due to `PROTECT`).
* Deleting an `Application` cascades its history rows.

---

## 6. ER diagram (Mermaid)

> Every concrete model is shown with key attributes; inherited `created_at`/`updated_at` are omitted for brevity. Relationship labels include the `on_delete` behavior. For nullable `StudentProfile.university`/`specialty` the parent side is `|o` (zero or one); all other parent sides are `||` (exactly one). Through/association models (`STUDENT_SKILL`, `OFFER_SKILL`, `OFFER_ALLOWED_UNIVERSITY`, `APPLICATION_STATUS_HISTORY`) are entities, matching the physical schema.

```mermaid
erDiagram
    USER ||--o| STUDENT_PROFILE : "has (CASCADE)"
    USER ||--o| COMPANY_PROFILE : "has (CASCADE)"
    USER ||--o{ APPLICATION : "submits as student (CASCADE)"
    USER ||--o{ APPLICATION_STATUS_HISTORY : "changed_by (PROTECT)"
    UNIVERSITY |o--o{ STUDENT_PROFILE : "students (PROTECT)"
    SPECIALTY |o--o{ STUDENT_PROFILE : "students (PROTECT)"

    STUDENT_PROFILE ||--o{ STUDENT_SKILL : "skills (CASCADE)"
    SKILL ||--o{ STUDENT_SKILL : "students (PROTECT)"
    STUDENT_PROFILE ||--o{ CV_EDUCATION : "cv_educations (CASCADE)"
    STUDENT_PROFILE ||--o{ CV_EXPERIENCE : "cv_experiences (CASCADE)"
    STUDENT_PROFILE ||--o{ CV_PROJECT : "cv_projects (CASCADE)"
    STUDENT_PROFILE ||--o{ CV_LANGUAGE : "cv_languages (CASCADE)"
    STUDENT_PROFILE ||--o| GITHUB_SNAPSHOT : "github_snapshot (CASCADE)"

    COMPANY_PROFILE ||--o{ INTERNSHIP_OFFER : "offers (CASCADE)"
    INTERNSHIP_OFFER ||--o{ OFFER_SKILL : "offer_skills (CASCADE)"
    SKILL ||--o{ OFFER_SKILL : "offer_skills (PROTECT)"
    INTERNSHIP_OFFER ||--o{ OFFER_ALLOWED_UNIVERSITY : "allowed_universities (CASCADE)"
    UNIVERSITY ||--o{ OFFER_ALLOWED_UNIVERSITY : "allowed_offers (PROTECT)"

    INTERNSHIP_OFFER ||--o{ APPLICATION : "applications (PROTECT)"
    APPLICATION ||--o{ APPLICATION_STATUS_HISTORY : "history (CASCADE)"

    USER {
        uuid id PK
        varchar email UK "max 254, lowercased"
        varchar role "student|company|admin"
        bool is_active
        bool is_staff
        bool is_superuser
    }
    STUDENT_PROFILE {
        uuid id PK
        uuid user_id FK,UK "OneToOne User CASCADE"
        varchar first_name "max 100, blank"
        varchar last_name "max 100, blank"
        uuid university_id FK "nullable PROTECT"
        uuid specialty_id FK "nullable PROTECT"
        varchar level "L1..DOCTORATE or blank"
        int graduation_year "nullable 2000..2040"
        varchar phone "max 20, DZ mobile regex"
        text bio "max 1000, blank"
        varchar github_username "max 100, blank"
        datetime github_synced_at "nullable"
    }
    COMPANY_PROFILE {
        uuid id PK
        uuid user_id FK,UK "OneToOne User CASCADE"
        varchar name "max 200, blank"
        varchar sector "max 200, blank"
        varchar wilaya "max 100, blank"
        text description "blank"
        varchar website "URL max 200, blank"
        varchar logo_url "URL max 200, blank"
        bool is_verified "default false, not in API"
    }
    UNIVERSITY {
        uuid id PK
        varchar name UK "max 200"
        varchar code UK "max 20, uppercased"
        varchar wilaya "max 100"
        bool is_partner "default false"
    }
    SPECIALTY {
        uuid id PK
        varchar name UK "max 200"
        varchar code UK "max 20, uppercased"
        varchar domain "max 100"
    }
    SKILL {
        uuid id PK
        varchar name UK "max 200"
        varchar slug UK "max 220, generated"
        varchar category "max 100"
        int points "1..100, check constraint"
    }
    STUDENT_SKILL {
        uuid id PK
        uuid student_id FK "StudentProfile CASCADE"
        uuid skill_id FK "Skill PROTECT"
    }
    CV_EDUCATION {
        uuid id PK
        uuid student_id FK "StudentProfile CASCADE"
        varchar institution "max 200"
        varchar degree "max 200"
        varchar field "max 200"
        date start_date
        date end_date "nullable, >= start_date"
        text description "blank"
    }
    CV_EXPERIENCE {
        uuid id PK
        uuid student_id FK "StudentProfile CASCADE"
        varchar title "max 200"
        varchar organization "max 200"
        date start_date
        date end_date "nullable, >= start_date"
        text description "blank"
    }
    CV_PROJECT {
        uuid id PK
        uuid student_id FK "StudentProfile CASCADE"
        varchar title "max 200"
        text description "required"
        varchar url "URL max 200, blank"
    }
    CV_LANGUAGE {
        uuid id PK
        uuid student_id FK "StudentProfile CASCADE"
        varchar name "max 100, unique per student"
        varchar level "A1|A2|B1|B2|C1|C2|NATIVE"
    }
    GITHUB_SNAPSHOT {
        uuid id PK
        uuid student_id FK,UK "OneToOne StudentProfile CASCADE"
        json repos "default []"
        json top_languages "default []"
        datetime fetched_at
        varchar etag "max 255, blank"
    }
    INTERNSHIP_OFFER {
        uuid id PK
        uuid company_id FK "CompanyProfile CASCADE"
        varchar title "max 200"
        text description "required"
        varchar type "STAGE|PFE"
        int duration_months "1..12"
        varchar wilaya "max 100"
        bool is_remote "default false"
        date deadline
        varchar status "DRAFT|PUBLISHED|CLOSED"
        bool is_restricted "default false"
    }
    OFFER_SKILL {
        uuid id PK
        uuid offer_id FK "InternshipOffer CASCADE"
        uuid skill_id FK "Skill PROTECT"
    }
    OFFER_ALLOWED_UNIVERSITY {
        uuid id PK
        uuid offer_id FK "InternshipOffer CASCADE"
        uuid university_id FK "University PROTECT"
    }
    APPLICATION {
        uuid id PK
        uuid student_id FK "User CASCADE"
        uuid offer_id FK "InternshipOffer PROTECT"
        varchar status "RECEIVED..REJECTED"
        decimal match_score "nullable 5,2"
        text cover_letter "max 3000, blank"
    }
    APPLICATION_STATUS_HISTORY {
        uuid id PK
        uuid application_id FK "Application CASCADE"
        varchar from_status "max 20, blank"
        varchar to_status "max 20"
        uuid changed_by_id FK "User PROTECT"
        text note "blank"
    }
```

**Mermaid ER relationship quick reference:**

| Diagram edge | Meaning |
|---|---|
| `USER ||--o| STUDENT_PROFILE` | one User has zero or one StudentProfile; each StudentProfile belongs to exactly one User |
| `USER ||--o{ APPLICATION` | one User (as student) has zero or many Applications; each Application belongs to exactly one User |
| `UNIVERSITY |o--o{ STUDENT_PROFILE` | zero or one University per StudentProfile (nullable); a University can be referenced by zero or many StudentProfiles |
| `STUDENT_PROFILE ||--o{ STUDENT_SKILL` | one StudentProfile has zero or many StudentSkill rows; each StudentSkill belongs to exactly one StudentProfile |
| `SKILL ||--o{ STUDENT_SKILL` | one Skill has zero or many StudentSkill rows; each StudentSkill references exactly one Skill |
| `INTERNSHIP_OFFER ||--o{ APPLICATION` | one InternshipOffer has zero or many Applications; each Application references exactly one InternshipOffer (`PROTECT` prevents deleting an offer that has applications) |

---

## 7. Layered class diagram (Mermaid)

The project follows **View → Service → Repository → Model** for most flows. Some views also call repositories/serializers directly (for example `RefreshView` uses `UserRepository`; offer/application detail views use repositories for lookups; `GitHubProfileView` calls `StudentProfileService` and `GitHubService`). The diagram shows the principal class dependencies by layer; it is intentionally a class-level dependency view, not a call-sequence diagram.

```mermaid
classDiagram
    namespace ViewLayer {
        class HealthView { <<view>> }
        class RegisterStudentView { <<view>> }
        class RegisterCompanyView { <<view>> }
        class LoginView { <<view>> }
        class RefreshView { <<view>> }
        class LogoutView { <<view>> }
        class MeView { <<view>> }
        class UniversityListView { <<view>> }
        class SpecialtyListView { <<view>> }
        class SkillListView { <<view>> }
        class SkillCreateView { <<view>> }
        class SkillDetailView { <<view>> }
        class CatalogImportView { <<view>> }
        class StudentProfileView { <<view>> }
        class StudentSkillsView { <<view>> }
        class CVEducationListCreateView { <<view>> }
        class CVEducationDetailView { <<view>> }
        class CVExperienceListCreateView { <<view>> }
        class CVExperienceDetailView { <<view>> }
        class CVProjectListCreateView { <<view>> }
        class CVProjectDetailView { <<view>> }
        class CVLanguageListCreateView { <<view>> }
        class CVLanguageDetailView { <<view>> }
        class GitHubProfileView { <<view>> }
        class GitHubRefreshView { <<view>> }
        class CompanyProfileView { <<view>> }
        class OfferListCreateView { <<view>> }
        class OfferDetailView { <<view>> }
        class CompanyOfferListView { <<view>> }
        class CompanyOfferDetailView { <<view>> }
        class CompanyOfferPublishView { <<view>> }
        class CompanyOfferCloseView { <<view>> }
        class ApplyOfferView { <<view>> }
        class ListMyApplicationsView { <<view>> }
        class RetrieveApplicationView { <<view>> }
        class ApplicationCandidateView { <<view>> }
        class StatusUpdateView { <<view>> }
        class CompanyOfferApplicationsView { <<view>> }
    }

    namespace ServiceLayer {
        class AuthService { <<service>> }
        class StudentProfileService { <<service>> }
        class StudentSkillService { <<service>> }
        class CVEducationService { <<service>> }
        class CVExperienceService { <<service>> }
        class CVProjectService { <<service>> }
        class CVLanguageService { <<service>> }
        class CompanyProfileService { <<service>> }
        class InternshipOfferService { <<service>> }
        class ApplicationService { <<service>> }
        class GitHubService { <<service>> }
        class MatchingService { <<service>> }
        class UniversityService { <<service>> }
        class SpecialtyService { <<service>> }
        class SkillService { <<service>> }
        class CatalogImportService { <<service>> }
    }

    namespace RepositoryLayer {
        class UserRepository { <<repository>> }
        class StudentProfileRepository { <<repository>> }
        class StudentSkillRepository { <<repository>> }
        class CVEducationRepository { <<repository>> }
        class CVExperienceRepository { <<repository>> }
        class CVProjectRepository { <<repository>> }
        class CVLanguageRepository { <<repository>> }
        class CompanyProfileRepository { <<repository>> }
        class InternshipOfferRepository { <<repository>> }
        class OfferSkillRepository { <<repository>> }
        class OfferAllowedUniversityRepository { <<repository>> }
        class ApplicationRepository { <<repository>> }
        class ApplicationStatusHistoryRepository { <<repository>> }
        class GithubSnapshotRepository { <<repository>> }
        class UniversityRepository { <<repository>> }
        class SpecialtyRepository { <<repository>> }
        class SkillRepository { <<repository>> }
    }

    namespace ModelLayer {
        class User { <<model>> }
        class StudentProfile { <<model>> }
        class StudentSkill { <<model>> }
        class CVEducation { <<model>> }
        class CVExperience { <<model>> }
        class CVProject { <<model>> }
        class CVLanguage { <<model>> }
        class CompanyProfile { <<model>> }
        class InternshipOffer { <<model>> }
        class OfferSkill { <<model>> }
        class OfferAllowedUniversity { <<model>> }
        class Application { <<model>> }
        class ApplicationStatusHistory { <<model>> }
        class GithubSnapshot { <<model>> }
        class University { <<model>> }
        class Specialty { <<model>> }
        class Skill { <<model>> }
    }

    %% ---------- View -> Service / Repository dependencies ----------
    RegisterStudentView ..> AuthService : uses
    RegisterCompanyView ..> AuthService : uses
    LoginView ..> AuthService : uses
    LogoutView ..> AuthService : uses
    RefreshView ..> UserRepository : uses
    MeView ..> User : serializes
    StudentProfileView ..> StudentProfileService : uses
    StudentSkillsView ..> StudentSkillService : uses
    CVEducationListCreateView ..> CVEducationService : uses
    CVEducationDetailView ..> CVEducationService : uses
    CVExperienceListCreateView ..> CVExperienceService : uses
    CVExperienceDetailView ..> CVExperienceService : uses
    CVProjectListCreateView ..> CVProjectService : uses
    CVProjectDetailView ..> CVProjectService : uses
    CVLanguageListCreateView ..> CVLanguageService : uses
    CVLanguageDetailView ..> CVLanguageService : uses
    GitHubProfileView ..> GitHubService : uses
    GitHubProfileView ..> StudentProfileService : uses
    GitHubRefreshView ..> GitHubService : uses
    GitHubRefreshView ..> StudentProfileService : uses
    CompanyProfileView ..> CompanyProfileService : uses
    UniversityListView ..> UniversityRepository : uses
    SpecialtyListView ..> SpecialtyRepository : uses
    SkillListView ..> SkillRepository : uses
    SkillCreateView ..> SkillService : uses
    SkillDetailView ..> SkillService : uses
    SkillDetailView ..> SkillRepository : looks up
    CatalogImportView ..> CatalogImportService : uses
    OfferListCreateView ..> InternshipOfferService : uses
    OfferListCreateView ..> MatchingService : scores
    OfferDetailView ..> InternshipOfferService : uses
    OfferDetailView ..> MatchingService : scores
    CompanyOfferListView ..> InternshipOfferService : uses
    CompanyOfferDetailView ..> InternshipOfferService : uses
    CompanyOfferDetailView ..> InternshipOfferRepository : looks up
    CompanyOfferPublishView ..> InternshipOfferService : uses
    CompanyOfferCloseView ..> InternshipOfferService : uses
    ApplyOfferView ..> ApplicationService : uses
    ListMyApplicationsView ..> ApplicationService : uses
    RetrieveApplicationView ..> ApplicationService : uses
    ApplicationCandidateView ..> ApplicationService : uses
    StatusUpdateView ..> ApplicationService : uses
    StatusUpdateView ..> ApplicationRepository : looks up
    CompanyOfferApplicationsView ..> ApplicationService : uses
    CompanyOfferApplicationsView ..> InternshipOfferRepository : looks up

    %% ---------- Service -> Repository dependencies ----------
    AuthService ..> UserRepository : uses
    StudentProfileService ..> StudentProfileRepository : uses
    StudentSkillService ..> StudentSkillRepository : uses
    StudentSkillService ..> SkillRepository : validates
    CVEducationService ..> CVEducationRepository : uses
    CVExperienceService ..> CVExperienceRepository : uses
    CVProjectService ..> CVProjectRepository : uses
    CVLanguageService ..> CVLanguageRepository : uses
    CompanyProfileService ..> CompanyProfileRepository : uses
    InternshipOfferService ..> InternshipOfferRepository : uses
    InternshipOfferService ..> OfferSkillRepository : uses
    InternshipOfferService ..> OfferAllowedUniversityRepository : uses
    ApplicationService ..> ApplicationRepository : uses
    ApplicationService ..> ApplicationStatusHistoryRepository : uses
    ApplicationService ..> InternshipOfferRepository : validates
    ApplicationService ..> MatchingService : scores
    GitHubService ..> GithubSnapshotRepository : uses
    GitHubService ..> StudentProfileRepository : reads
    MatchingService ..> StudentSkillRepository : reads
    UniversityService ..> UniversityRepository : uses
    SpecialtyService ..> SpecialtyRepository : uses
    SkillService ..> SkillRepository : uses
    CatalogImportService ..> UniversityRepository : upserts
    CatalogImportService ..> SpecialtyRepository : upserts
    CatalogImportService ..> SkillRepository : upserts

    %% ---------- Repository -> Model dependencies ----------
    UserRepository ..> User : queries
    StudentProfileRepository ..> StudentProfile : queries
    StudentSkillRepository ..> StudentSkill : queries
    CVEducationRepository ..> CVEducation : queries
    CVExperienceRepository ..> CVExperience : queries
    CVProjectRepository ..> CVProject : queries
    CVLanguageRepository ..> CVLanguage : queries
    CompanyProfileRepository ..> CompanyProfile : queries
    InternshipOfferRepository ..> InternshipOffer : queries
    OfferSkillRepository ..> OfferSkill : queries
    OfferAllowedUniversityRepository ..> OfferAllowedUniversity : queries
    ApplicationRepository ..> Application : queries
    ApplicationStatusHistoryRepository ..> ApplicationStatusHistory : queries
    GithubSnapshotRepository ..> GithubSnapshot : queries
    UniversityRepository ..> University : queries
    SpecialtyRepository ..> Specialty : queries
    SkillRepository ..> Skill : queries

    %% ---------- Domain model relationships ----------
    User "1" --> "0..1" StudentProfile : has
    User "1" --> "0..1" CompanyProfile : has
    User "1" --> "0..*" Application : student
    User "1" --> "0..*" ApplicationStatusHistory : changed_by
    StudentProfile "0..*" --> "0..1" University : studies_at
    StudentProfile "0..*" --> "0..1" Specialty : studies
    StudentProfile "1" --> "0..*" StudentSkill : has
    Skill "1" --> "0..*" StudentSkill : tagged_in
    StudentProfile "1" --> "0..*" CVEducation : has
    StudentProfile "1" --> "0..*" CVExperience : has
    StudentProfile "1" --> "0..*" CVProject : has
    StudentProfile "1" --> "0..*" CVLanguage : has
    StudentProfile "1" --> "0..1" GithubSnapshot : has
    CompanyProfile "1" --> "0..*" InternshipOffer : publishes
    InternshipOffer "1" --> "0..*" OfferSkill : requires
    Skill "1" --> "0..*" OfferSkill : required_in
    InternshipOffer "1" --> "0..*" OfferAllowedUniversity : allows
    University "1" --> "0..*" OfferAllowedUniversity : allowed_for
    InternshipOffer "1" --> "0..*" Application : receives
    Application "1" --> "0..*" ApplicationStatusHistory : history
```

### 7.1 Notes on the class diagram

* **Views → Services:** auth registration/login/logout go through `AuthService`; `RefreshView` is the exception (uses `TokenRefreshSerializer` + `UserRepository` directly). Student/catalog/company/offer/application/GitHub views call the corresponding service for write/business operations.
* **Services → Repositories:** business services own validation/transactions and call repositories for ORM access. `MatchingService` reads the student's skill IDs through `StudentSkillRepository` and computes scores with the pure functions in `apps.matching.scoring` (`calculate_match_score`). `ApplicationService` also calls `GitHubService.get_candidate_github` for candidate payloads (cached data only).
* **Repositories → Models:** each repository wraps queries/writes for its model(s); no raw SQL is used.
* **Cross-cutting:** `apps.core.exceptions` defines the domain exception hierarchy mapped by the custom DRF exception handler; serializers validate/transform data at the view boundary; `apps.core.pagination.StandardPagination` is used by list views. These are omitted from the class diagram to keep the four-layer structure visible.
* **No matching models:** `apps.matching` has no `models.py` classes or repository; scoring is pure computation plus repository reads. Its URL include is commented out in `config/urls.py`, so matching is not exposed as a separate HTTP API.

---

*End of document.*
