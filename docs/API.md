# DZ-StageTrack — Frontend API Reference

> Scope: this document describes the **implemented HTTP API** of DZ-StageTrack under `/api/v1`.
> It was written from the real code in `config/`, `apps/`, and `docs/openapi.yml`; it does not invent endpoints or fields.
> Anything where the real code and `docs/openapi.yml` differ is called out in **§7 Discrepancies and unclear behaviour**.

## 1. General conventions

### 1.1 Base URL and documentation URLs

| Item | Value |
|---|---|
| Local base URL (example) | `http://localhost:8000/api/v1` |
| API prefix | `/api/v1` |
| Route style | No trailing slash on API routes (for example `/api/v1/offers`, not `/api/v1/offers/`) |
| OpenAPI schema | `GET /schema/` (outside `/api/v1`) |
| Swagger UI | `GET /docs/` (outside `/api/v1`) |
| Django admin | `/admin/` (outside `/api/v1`) |
| Content type | JSON request/response (`application/json`) except `POST /api/v1/catalog/import` which is `multipart/form-data` |
| Renderer | JSON only is configured (`DEFAULT_RENDERER_CLASSES = JSONRenderer`) |

All paths in the endpoint sections below include the `/api/v1` prefix.

### 1.2 Authentication: JWT flow

* Authentication is JWT Bearer authentication (`rest_framework_simplejwt`).
* Default lifetimes: **access 15 minutes**, **refresh 7 days** (env-overridable via `JWT_ACCESS_TOKEN_LIFETIME_MINUTES`, `JWT_REFRESH_TOKEN_LIFETIME_DAYS`).
* Algorithm: HS256. Header type: `Authorization: Bearer <access_token>`.
* Access tokens contain custom claims `role` and `email` in addition to SimpleJWT's standard claims (`user_id`, `exp`, etc.).
* Refresh token rotation is enabled by default (`ROTATE_REFRESH_TOKENS=True`) and the old refresh token is blacklisted after rotation (`BLACKLIST_AFTER_ROTATION=True`).
* `UPDATE_LAST_LOGIN=False`.

**Normal flow**

1. **Register** (`POST /api/v1/auth/register/student` or `/register/company`) or **login** (`POST /api/v1/auth/login`) returns:
   ```json
   {
     "access": "<jwt access token>",
     "refresh": "<jwt refresh token>",
     "user": {
       "id": "11111111-1111-4111-8111-111111111111",
       "email": "student@example.com",
       "role": "student",
       "created_at": "2026-01-10T09:00:00Z"
     }
   }
   ```
2. Send `Authorization: Bearer <access>` on protected requests.
3. When the access token expires, call `POST /api/v1/auth/refresh` with `{"refresh": "<current refresh>"}`. Because rotation is enabled, the response contains a **new** `access` **and a new `refresh`**:
   ```json
   {
     "access": "<new access token>",
     "refresh": "<new refresh token>"
   }
   ```
   The previous refresh token is blacklisted and can no longer be used. Store the returned refresh token immediately.
4. **Logout** (`POST /api/v1/auth/logout`) requires a valid **access** token in the `Authorization` header and the refresh token in the body `{"refresh": "<refresh>"}`. It blacklists that refresh token and returns `204 No Content`.
   * Blacklisting a refresh token does not revoke already-issued access tokens; they remain usable until they expire (no access-token blacklist is configured).
   * The refresh endpoint itself is public (`authentication_classes=[]`); only the refresh token in the body is used.

**Refresh error distinction (important):** missing/malformed request shape returns `400 validation_error`; an invalid, expired, blacklisted, or inactive-user refresh token returns `401 invalid_credentials` with `"Invalid or expired refresh token."` (the generated OpenAPI schema lists 400 for this case — see §7).

### 1.3 Roles

Roles are lowercase strings in the `role` field:

| Role | Meaning | Self-registration |
|---|---|---|
| `student` | Student account; owns a `StudentProfile` and CV data | `POST /api/v1/auth/register/student` forces role `student` |
| `company` | Company account; owns a `CompanyProfile` and offers | `POST /api/v1/auth/register/company` forces role `company` |
| `admin` | Administrator; catalog writes/import; may access Django admin if staff | Not possible through the public API |

* Registration serializer ignores/does not expose a `role` field; even if a client sends `"role": "admin"`, the view passes the hard-coded role `"student"` / `"company"` to `AuthService.register`.
* Admin users are created outside the public API (Django admin/management command).
* Role checks for most apps use active + matching role. `IsAdminOrReadOnly` requires authenticated + active, reads allowed to any authenticated active user, writes only role `admin`.

### 1.4 Pagination

`StandardPagination` is used by catalog lists, student offer list, company offer list, student applications, and company-offer applications.

* Default page size: **20**.
* Query parameters: `page` (1-based page number) and `page_size` (maximum **100**; larger values are clamped to 100).
* Response envelope (all four keys are always present):
  ```json
  {
    "count": 42,
    "next": "http://localhost:8000/api/v1/offers?page=2",
    "previous": null,
    "results": []
  }
  ```
* `next` and `previous` are absolute URLs or `null`.
* Requesting an out-of-range/invalid page returns `404` with code `not_found` (DRF pagination `NotFound`; message is DRF's `"Invalid page."` which may be localized).
* Several endpoints return **plain JSON arrays** and are not paginated: `GET /students/me/skills`, all CV list endpoints, and all catalog/student/company/offer detail endpoints. See each endpoint.

### 1.5 Error format

All handled errors use the same envelope:

```json
{
  "error": {
    "code": "validation_error",
    "message": "Validation failed.",
    "details": {}
  }
}
```

* `error.code` is a stable snake_case machine code.
* `error.message` is a human-readable message.
* `error.details` is an object; it is `{}` when no field-level details exist, otherwise field errors or domain details.
* DRF/Django `ValidationError` produces `400` / `validation_error`:
  * serializer field errors appear under field names, e.g. `{"email": ["This field is required."]}` (messages are localized by Django/DRF; `LANGUAGE_CODE = "fr"`).
  * non-field errors from DRF can appear as `{"non_field_errors": [...]}` or a field-keyed object.
  * Django password-validator errors are wrapped as `details = {"messages": ["..."]}`.
  * domain `apps.core.exceptions.ValidationError` uses its own message and details, e.g. `{"end_date": "End date cannot be before start date."}`.

#### Error catalogue

| HTTP | `error.code` | Typical `message` | When it occurs |
|---:|---|---|---|
| 400 | `validation_error` | `"Validation failed."` or a domain message | Serializer/field validation, password-validator errors, domain validation errors (date order, unknown skill IDs, invalid GitHub username), invalid import content |
| 400 | `bad_request` | DRF parse error detail | Malformed JSON/request rejected by DRF before serializer validation |
| 400 | `offer_not_available` | `"This offer is not available for applications."` | Apply to a `CLOSED` offer or an offer whose deadline is before today |
| 401 | `unauthorized` | DRF/JWT error detail (e.g. missing/invalid/expired access token) | No Bearer token on a protected endpoint, or invalid/expired access token |
| 401 | `invalid_credentials` | `"Invalid email or password."` / `"Invalid or expired refresh token."` | Login with wrong email/password; refresh with bad/expired/blacklisted/inactive-user refresh; logout with invalid/expired/blacklisted refresh |
| 403 | `forbidden` | `"You do not have permission to perform this action."` or `"You do not have access to this resource."` | Authenticated user has the wrong role, or lacks access to an application/resource |
| 403 | `account_disabled` | `"This account has been disabled."` | Login with correct password for an inactive user |
| 403 | `offer_restricted` | `"This offer is restricted and cannot be accessed."` | Student applies to a restricted offer and their university is missing or not in the allowed list |
| 404 | `not_found` | `"The requested resource was not found."` or endpoint-specific message (e.g. `"Offer not found."`, `"Education not found."`) | Resource does not exist, is not visible/owned, or pagination page is invalid |
| 405 | `method_not_allowed` | DRF detail | HTTP method not supported on the route |
| 409 | `invalid_transition` | `"Invalid state transition."` | Invalid offer/application state transition or update/delete in a forbidden offer state; `details` may name the state restriction |
| 409 | `invalid_reference` | `"Referenced resource not found."` | Student profile update with unknown `university_id` / `specialty_id` |
| 409 | `duplicate_application` | `"An application for this offer already exists."` | Student already applied to this offer |
| 409 | `duplicate_entry` | `"An entry with this identifier already exists."` | Duplicate skill (service check) or duplicate CV language for the same student |
| 409 | `email_already_used` | `"An account with this email already exists."` | Registration with an email that already exists (case-insensitive check) |
| 409 | `resource_in_use` | `"Cannot delete this resource because it is referenced by other records."` | Deleting a skill referenced by student/offer skills (`ProtectedError`) |
| 422 | `business_rule_violation` | `"Offer cannot be published."` / `"No GitHub username is set."` | Publishing an offer that misses requirements; GitHub refresh without username |
| 429 | `rate_limited` | DRF throttle detail | Throttle limit exceeded |
| 500 | `internal_error` | `"An internal server error occurred."` | Unhandled server exception (see §7 for known triggers) |
| 503 | `external_service_error` | `"GitHub is temporarily unavailable."` / `"GitHub data is temporarily unavailable."` | GitHub refresh fails (rate limit/unavailable/HTTP error/5xx/bad payload) and no cached snapshot exists |

Common error response examples:

```json
// 401 from missing/invalid Bearer token
{
  "error": {
    "code": "unauthorized",
    "message": "Authentication credentials were not provided.",
    "details": {}
  }
}
```

```json
// 403 from a role/permission check
{
  "error": {
    "code": "forbidden",
    "message": "You do not have permission to perform this action.",
    "details": {}
  }
}
```

```json
// 400 field error (shape)
{
  "error": {
    "code": "validation_error",
    "message": "Validation failed.",
    "details": {
      "email": ["Enter a valid email address."]
    }
  }
}
```

```json
// 404 manual view response
{
  "error": {
    "code": "not_found",
    "message": "Offer not found.",
    "details": {}
  }
}
```

### 1.6 Throttling

Configured in `DEFAULT_THROTTLE_CLASSES` / `DEFAULT_THROTTLE_RATES`:

| Scope | Default rate | Applied to |
|---|---:|---|
| `anon` | `100/min` | Anonymous requests to endpoints using default throttle classes |
| `user` | `1000/min` | Authenticated requests to endpoints using default throttle classes |
| `auth` | `10/min` | `POST /auth/register/student`, `POST /auth/register/company`, `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout` (`AuthThrottle`, overrides default throttle classes) |

* Rates are env-overridable (`THROTTLE_ANON_RATE`, `THROTTLE_USER_RATE`, `THROTTLE_AUTH_RATE`).
* `GET /api/v1/health` has `throttle_classes = []` (no throttling).
* Default-throttle endpoints can therefore return `429` / `rate_limited`; tests/development may still hit limits. Auth endpoints are limited by IP for the public endpoints (`authentication_classes=[]`) and by user/IP for logout.

### 1.7 CORS and browser usage

* `corsheaders.middleware.CorsMiddleware` is enabled; `CORS_ALLOW_CREDENTIALS=True`.
* Allowed origins come from environment `CORS_ALLOWED_ORIGINS`; development settings use `http://localhost:5173` and `http://127.0.0.1:5173`; production reads the env list.
* Authentication uses the `Authorization` header, not cookies; frontend should attach the Bearer header explicitly.

### 1.8 Global errors on almost every endpoint

Unless a section says otherwise, every protected endpoint can also return:

* `401 unauthorized` — missing, malformed, expired, or otherwise invalid access token (JWT authentication runs before permissions);
* `429 rate_limited` — throttle exceeded;
* `500 internal_error` — unexpected server error (including known profile/permission edge cases listed in §7);
* `405 method_not_allowed` — unsupported method.

`GET /api/v1/health` is public and unthrottled. The public auth endpoints (`register/*`, `login`, `refresh`) do not use access-token authentication and are throttled by `auth`. `logout` is protected. Endpoint sections below list common errors compactly and then the endpoint-specific errors in full.

---

## 2. Shared response shapes

These shapes are reused by the endpoint examples. Fields shown are exactly what the serializers/models return; **read-only** fields cannot be written even if sent.

### 2.1 `User`

| Field | Type | Notes |
|---|---|---|
| `id` | UUID string | read-only |
| `email` | string (email) | read-only |
| `role` | `student` \| `company` \| `admin` | read-only |
| `created_at` | ISO date-time | read-only |

### 2.2 `University`

| Field | Type | Notes |
|---|---|---|
| `id` | UUID | read-only |
| `name` | string ≤200 | |
| `code` | string ≤20 | stored uppercase |
| `wilaya` | string ≤100 | |
| `is_partner` | boolean | |
| `created_at`, `updated_at` | ISO date-time | read-only |

### 2.3 `Specialty`

| Field | Type | Notes |
|---|---|---|
| `id` | UUID | read-only |
| `name` | string ≤200 | |
| `code` | string ≤20 | stored uppercase |
| `domain` | string ≤100 | |
| `created_at`, `updated_at` | ISO date-time | read-only |

### 2.4 `Skill`

| Field | Type | Notes |
|---|---|---|
| `id` | UUID | read-only |
| `name` | string ≤200 | |
| `slug` | string ≤220 | read-only; generated from name (`C++`→`cpp`, `C#`→`csharp`, leading `.`→`dot...`) |
| `category` | string ≤100 | |
| `points` | integer 1–100 | |
| `created_at`, `updated_at` | ISO date-time | read-only |

### 2.5 `StudentProfile` (actual response)

| Field | Type | Notes |
|---|---|---|
| `id` | UUID | read-only |
| `first_name` | string ≤100 | may be `""` |
| `last_name` | string ≤100 | may be `""` |
| `university` | `University` object or `null` | nested; read-only |
| `specialty` | `Specialty` object or `null` | nested; read-only |
| `level` | enum or `""` | `L1,L2,L3,M1,M2,ING1,ING2,ING3,ING4,ING5,DOCTORATE` or blank |
| `graduation_year` | integer 2000–2040 or `null` | |
| `phone` | string ≤20 or `""` | regex `^(\+213|0)[567]\d{8}$` when non-empty |
| `bio` | string ≤1000 | may be `""` |
| `github_username` | string | read-only via profile endpoint (use GitHub PUT endpoint) |
| `github_synced_at` | ISO date-time or `null` | read-only |
| `created_at`, `updated_at` | ISO date-time | read-only |

**Actual implementation quirk:** the response **does not include a `skills` key**. `StudentProfileSerializer` declares `skills` with `source="student_skills.skill"`, but the model relation is `related_name="skills"`; DRF skips the unresolved field. (`university_id` and `specialty_id` are write-only and also do not appear in responses.) OpenAPI declares `skills` as required — see §7.

### 2.6 `CompanyProfile`

| Field | Type | Notes |
|---|---|---|
| `id` | UUID | read-only |
| `name` | string ≤200 | may be `""` |
| `sector` | string ≤200 | may be `""` |
| `wilaya` | string ≤100 | may be `""` |
| `description` | string | may be `""` |
| `website` | URL string ≤200 | may be `""`; validated by `URLValidator` when non-empty |
| `logo_url` | URL string ≤200 | may be `""`; validated by `URLValidator` when non-empty |
| `created_at`, `updated_at` | ISO date-time | read-only |

`is_verified` exists on the model but is **not exposed** by any API serializer.

### 2.7 Offer embedded objects

* `OfferSkill`: `{ "id": UUID, "name": string, "points": integer }` — note `id` is the **skill** ID (`OfferSkillSerializer` sources `skill.id/name/points`).
* `OfferAllowedUniversity`: `{ "id": UUID, "name": string, "code": string, "wilaya": string, "is_partner": boolean }` — `id` is the university ID.
* `CompanyNested`: `{ "id": UUID, "name": string, "wilaya": string, "logo_url": string|null }`.

### 2.8 Offer response shapes

**`InternshipOfferDetail`** (used by company create/update/publish/close/company detail and shared detail for company):

| Field | Type | Notes |
|---|---|---|
| `id` | UUID | read-only |
| `title` | string ≤200 | |
| `description` | string | |
| `type` | `STAGE` \| `PFE` | |
| `duration_months` | integer 1–12 | |
| `wilaya` | string ≤100 | |
| `is_remote` | boolean | |
| `deadline` | date `YYYY-MM-DD` | |
| `status` | `DRAFT` \| `PUBLISHED` \| `CLOSED` | |
| `is_restricted` | boolean | |
| `company` | `CompanyNested` | |
| `skills` | `OfferSkill[]` | ordered by skill name |
| `allowed_universities` | `OfferAllowedUniversity[]` | ordered by university name |
| `created_at`, `updated_at` | ISO date-time | |

**`StudentOfferList`** (student offer list and student branch of shared offer detail):

Fields: `id`, `title`, `description`, `type`, `duration_months`, `wilaya`, `is_remote`, `deadline`, `status`, `is_restricted`, `company` (`CompanyNested`), `skills` (`OfferSkill[]`), `match_score` (`decimal string` with 2 decimal places or `null`), `created_at`.
It intentionally **excludes `allowed_universities` and `updated_at`**.

**`CompanyOfferList`** (company offer list):

Fields: `id`, `title`, `type`, `duration_months`, `wilaya`, `is_remote`, `deadline`, `status`, `is_restricted`, `skills` (`OfferSkill[]`), `allowed_universities` (`OfferAllowedUniversity[]`), `created_at`.
It **excludes** `description`, `company`, `updated_at`.

### 2.9 Application response shapes

**`ApplicationList`**

| Field | Type | Notes |
|---|---|---|
| `id` | UUID | |
| `status` | `RECEIVED` \| `IN_REVIEW` \| `INTERVIEW` \| `ACCEPTED` \| `REJECTED` | |
| `match_score` | decimal string (2 dp) or `null` | |
| `offer` | `{ "id": UUID, "title": string }` | |
| `created_at` | ISO date-time | |

**`ApplicationDetail`**

| Field | Type | Notes |
|---|---|---|
| `id` | UUID | |
| `student` | `{ "id": UUID, "email": string }` | |
| `offer` | `{ "id": UUID, "title": string }` | |
| `status` | application status enum | |
| `match_score` | decimal string (2 dp) or `null` | read-only; computed at apply time and stored |
| `cover_letter` | string | may be `""` |
| `created_at`, `updated_at` | ISO date-time | |
| `history` | array of history rows | newest first (model default `-created_at`) |

Each history row: `{ "id": UUID, "from_status": string, "to_status": string, "changed_by": string, "note": string, "created_at": ISO date-time }`.
`changed_by` is the **email string** of the user who made the change. The first row created with an application has `from_status: ""`, `to_status: "RECEIVED"`, `note: "Application created."`.

### 2.10 GitHub snapshot payloads

**`GitHubSnapshot`** (returned by GET/PUT `/students/me/github` and POST `/students/me/github/refresh`):

| Field | Type | Notes |
|---|---|---|
| `username` | string | `""` if not set |
| `synced_at` | ISO date-time or `null` | profile `github_synced_at`; only updated on successful fetch `200` with ETag/OK, not on 304 |
| `repos` | array of objects | normalized fields below; `[]` if no snapshot |
| `top_languages` | array of `{ "language": string, "count": integer }` | counted from non-fork repos, highest count first, ties language alphabetically |
| `fetched_at` | ISO date-time or `null` | snapshot fetch timestamp; updated on 200 and 304; `null` if no snapshot |
| `stale` | boolean | `true` only when refresh fell back to an existing snapshot after GitHub rate-limit/unavailability |

Normalized repo object stored in `repos`: `{ "name": string|null, "description": string|null, "url": string, "language": string|null, "stars": integer, "updated_at": string|null }`.

**Candidate GitHub subset** (inside `GET /applications/{id}/candidate`): `{ "username": string, "repos": [...], "top_languages": [...], "fetched_at": ISO date-time }` or `null` when the candidate has no profile or no snapshot. It omits `synced_at` and `stale` and never calls GitHub.

### 2.11 Candidate payload

Returned by `GET /api/v1/applications/{application_id}/candidate`:

```json
{
  "student": { "id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", "email": "student@example.com" },
  "profile": {
    "first_name": "Amina",
    "last_name": "Benali",
    "university": { "id": "11111111-1111-4111-8111-111111111111", "name": "University of Algiers", "code": "UALGER" }
  },
  "skills": [
    { "id": "22222222-2222-4222-8222-222222222222", "name": "Python", "points": 80 }
  ],
  "cv": {
    "educations": [
      {
        "id": "33333333-3333-4333-8333-333333333333",
        "institution": "USTHB",
        "degree": "Licence",
        "field": "Computer Science",
        "start_date": "2022-09-01",
        "end_date": "2025-06-30"
      }
    ],
    "experiences": [
      {
        "id": "44444444-4444-4444-8444-444444444444",
        "title": "Backend Intern",
        "organization": "Example Co",
        "start_date": "2024-06-01",
        "end_date": "2024-08-31",
        "description": "Built REST APIs."
      }
    ],
    "projects": [
      {
        "id": "55555555-5555-4555-8555-555555555555",
        "title": "Portal",
        "description": "Student portal project.",
        "url": "https://example.com/portal"
      }
    ],
    "languages": [
      { "id": "66666666-6666-4666-8666-666666666666", "name": "Arabic", "level": "NATIVE" }
    ]
  },
  "github": {
    "username": "octocat",
    "repos": [],
    "top_languages": [{ "language": "Python", "count": 2 }],
    "fetched_at": "2026-01-15T10:00:00Z"
  }
}
```

All arrays are present even if empty. `profile` is `null` when no `StudentProfile` exists; `skills` is then `[]`, `cv` arrays are `[]`, and `github` is `null`. Candidate CV education items omit `description`; experience items include `description`; project items omit `created_at`/`updated_at`; language items contain only `id`, `name`, `level`. CV item ordering comes from model defaults/query order: educations and experiences `-start_date`, projects `-created_at`, languages `name`.

---

## 3. Endpoint index (60 operations)

| # | Method | Path | Who can call | Success |
|---:|---|---|---|---|
| 1 | GET | `/api/v1/health` | Public | 200 |
| 2 | POST | `/api/v1/auth/register/student` | Public | 201 |
| 3 | POST | `/api/v1/auth/register/company` | Public | 201 |
| 4 | POST | `/api/v1/auth/login` | Public | 200 |
| 5 | POST | `/api/v1/auth/refresh` | Public (valid refresh body) | 200 |
| 6 | POST | `/api/v1/auth/logout` | Any authenticated user | 204 |
| 7 | GET | `/api/v1/auth/me` | Any authenticated user | 200 |
| 8 | GET | `/api/v1/universities` | Any active authenticated user | 200 paginated |
| 9 | GET | `/api/v1/specialties` | Any active authenticated user | 200 paginated |
| 10 | GET | `/api/v1/skills` | Any active authenticated user | 200 paginated |
| 11 | POST | `/api/v1/skills` | Admin (declared) | **405 in current routing** (declared `SkillCreateView` is shadowed; see §4.3 and §7) |
| 12 | GET | `/api/v1/skills/{skill_id}` | Any active authenticated user | 200 |
| 13 | PATCH | `/api/v1/skills/{skill_id}` | Admin | 200 |
| 14 | DELETE | `/api/v1/skills/{skill_id}` | Admin | 204 |
| 15 | POST | `/api/v1/catalog/import` | Admin | 200 |
| 16 | GET | `/api/v1/students/me` | Student | 200 |
| 17 | PATCH | `/api/v1/students/me` | Student | 200 |
| 18 | GET | `/api/v1/students/me/skills` | Student | 200 |
| 19 | PUT | `/api/v1/students/me/skills` | Student | 200 |
| 20 | GET | `/api/v1/students/me/cv/educations` | Student | 200 |
| 21 | POST | `/api/v1/students/me/cv/educations` | Student | 201 |
| 22 | GET | `/api/v1/students/me/cv/educations/{education_id}` | Student (own) | 200 |
| 23 | PATCH | `/api/v1/students/me/cv/educations/{education_id}` | Student (own) | 200 |
| 24 | DELETE | `/api/v1/students/me/cv/educations/{education_id}` | Student (own) | 204 |
| 25 | GET | `/api/v1/students/me/cv/experiences` | Student | 200 |
| 26 | POST | `/api/v1/students/me/cv/experiences` | Student | 201 |
| 27 | GET | `/api/v1/students/me/cv/experiences/{experience_id}` | Student (own) | 200 |
| 28 | PATCH | `/api/v1/students/me/cv/experiences/{experience_id}` | Student (own) | 200 |
| 29 | DELETE | `/api/v1/students/me/cv/experiences/{experience_id}` | Student (own) | 204 |
| 30 | GET | `/api/v1/students/me/cv/projects` | Student | 200 |
| 31 | POST | `/api/v1/students/me/cv/projects` | Student | 201 |
| 32 | GET | `/api/v1/students/me/cv/projects/{project_id}` | Student (own) | 200 |
| 33 | PATCH | `/api/v1/students/me/cv/projects/{project_id}` | Student (own) | 200 |
| 34 | DELETE | `/api/v1/students/me/cv/projects/{project_id}` | Student (own) | 204 |
| 35 | GET | `/api/v1/students/me/cv/languages` | Student | 200 |
| 36 | POST | `/api/v1/students/me/cv/languages` | Student | 201 |
| 37 | GET | `/api/v1/students/me/cv/languages/{language_id}` | Student (own) | 200 |
| 38 | PATCH | `/api/v1/students/me/cv/languages/{language_id}` | Student (own) | 200 |
| 39 | DELETE | `/api/v1/students/me/cv/languages/{language_id}` | Student (own) | 204 |
| 40 | GET | `/api/v1/students/me/github` | Student | 200 |
| 41 | PUT | `/api/v1/students/me/github` | Student | 200 |
| 42 | POST | `/api/v1/students/me/github/refresh` | Student | 200 |
| 43 | GET | `/api/v1/companies/me` | Company | 200 |
| 44 | PATCH | `/api/v1/companies/me` | Company | 200 |
| 45 | GET | `/api/v1/offers` | Student | 200 paginated |
| 46 | POST | `/api/v1/offers` | Company | 201 |
| 47 | GET | `/api/v1/offers/{offer_id}` | Authenticated student (visible) or owning company* | 200 |
| 48 | GET | `/api/v1/companies/me/offers` | Company | 200 paginated |
| 49 | POST | `/api/v1/companies/me/offers` | Company | 201 |
| 50 | GET | `/api/v1/companies/me/offers/{offer_id}` | Company (own) | 200 |
| 51 | PATCH | `/api/v1/companies/me/offers/{offer_id}` | Company (own) | 200 |
| 52 | DELETE | `/api/v1/companies/me/offers/{offer_id}` | Company (own) | 204 |
| 53 | POST | `/api/v1/companies/me/offers/{offer_id}/publish` | Company (own) | 200 |
| 54 | POST | `/api/v1/companies/me/offers/{offer_id}/close` | Company (own) | 200 |
| 55 | POST | `/api/v1/offers/{offer_id}/apply` | Student | 201 |
| 56 | GET | `/api/v1/applications/me` | Student | 200 paginated |
| 57 | GET | `/api/v1/applications/{application_id}` | Owning student or company owning the offer | 200 |
| 58 | GET | `/api/v1/applications/{application_id}/candidate` | Owning student or company owning the offer | 200 |
| 59 | PATCH | `/api/v1/applications/{application_id}/status` | Owning student or company owning the offer | 200 |
| 60 | GET | `/api/v1/companies/me/offers/{offer_id}/applications` | Company (own offer) | 200 paginated |

\* `GET /offers/{offer_id}` has a permission bug for anonymous callers; see the endpoint and §7.

---

## 4. Endpoints in detail

### 4.1 Health

#### `GET /api/v1/health`

* **Who can call:** public (`AllowAny`, `authentication_classes = []`, `throttle_classes = []`); no `Authorization` header is required and no throttle applies.
* **Path/query params:** none.
* **Request body:** none.

**Success `200 OK`**

```json
{
  "status": "ok"
}
```

**Errors:** none expected for GET. Unsupported methods return `405 method_not_allowed` (DRF default handler; no authentication check because permission is `AllowAny`).

---

### 4.2 Authentication

#### `POST /api/v1/auth/register/student`

* **Who can call:** public. View has `permission_classes = [AllowAny]`, `authentication_classes = []`, `throttle_classes = [AuthThrottle]`; role is forced to `"student"`.
* **Path/query params:** none.
* **Request body (`application/json`)**:

| Field | Type | Required | Constraints / notes |
|---|---|---:|---|
| `email` | string | yes | Valid email format; stored lowercase; uniqueness checked case-insensitively |
| `password` | string | yes | Minimum 8 characters at serializer level; additionally validated by Django password validators (similarity, minimum length, common password, numeric-only); write-only |
| `password_confirm` | string | yes | Must equal `password`; write-only |

**Success `201 Created`**

```json
{
  "access": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ1c2VyX2lkIjoiMTExMTExMTEtMTExMS00MTExLTgxMTEtMTExMTExMTExMTExIiwicm9sZSI6InN0dWRlbnQiLCJlbWFpbCI6InN0dWRlbnRAZXhhbXBsZS5jb20ifQ.signature",
  "refresh": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ1c2VyX2lkIjoiMTExMTExMTEtMTExMS00MTExLTgxMTEtMTExMTExMTExMTExIn0.signature",
  "user": {
    "id": "11111111-1111-4111-8111-111111111111",
    "email": "student@example.com",
    "role": "student",
    "created_at": "2026-01-10T09:00:00Z"
  }
}
```

**Errors**

| HTTP | Code | When |
|---:|---|---|
| 400 | `validation_error` | Missing/invalid fields; password shorter than 8; password mismatch (`details: {"password_confirm": "Passwords do not match."}`); Django password validator failure (`details: {"messages": ["..."]}`) |
| 409 | `email_already_used` | Email already exists (case-insensitive); message `"An account with this email already exists."`, details `{"email": "<submitted email>"}` |
| 429 | `rate_limited` | `auth` throttle (default 10/min) exceeded |
| 500 | `internal_error` | Unexpected server error |

---

#### `POST /api/v1/auth/register/company`

* **Who can call:** public (`AllowAny`, no authentication classes, `AuthThrottle`); role is forced to `"company"`.
* **Path/query params:** none.
* **Request body:** same fields/constraints as register student.

**Success `201 Created`**

```json
{
  "access": "<jwt access token>",
  "refresh": "<jwt refresh token>",
  "user": {
    "id": "22222222-2222-4222-8222-222222222222",
    "email": "company@example.com",
    "role": "company",
    "created_at": "2026-01-10T09:00:00Z"
  }
}
```

**Errors:** same as register student: `400 validation_error`, `409 email_already_used`, `429 rate_limited`, `500 internal_error`.

---

#### `POST /api/v1/auth/login`

* **Who can call:** public (`AllowAny`, no authentication classes, `AuthThrottle`).
* **Path/query params:** none.
* **Request body (`application/json`)**:

| Field | Type | Required | Constraints |
|---|---|---:|---|
| `email` | string | yes | Valid email format |
| `password` | string | yes | Non-blank; write-only |

**Success `200 OK`**

```json
{
  "access": "<jwt access token>",
  "refresh": "<jwt refresh token>",
  "user": {
    "id": "11111111-1111-4111-8111-111111111111",
    "email": "student@example.com",
    "role": "student",
    "created_at": "2026-01-10T09:00:00Z"
  }
}
```

**Errors**

| HTTP | Code | When |
|---:|---|---|
| 400 | `validation_error` | Missing field or invalid email format |
| 401 | `invalid_credentials` | Unknown email or wrong password; message `"Invalid email or password."` (same generic message for both to avoid enumeration) |
| 403 | `account_disabled` | Correct password but `is_active=False`; message `"This account has been disabled."` |
| 429 | `rate_limited` | `auth` throttle exceeded |
| 500 | `internal_error` | Unexpected server error |

---

#### `POST /api/v1/auth/refresh`

* **Who can call:** public (`AllowAny`, no authentication classes, `AuthThrottle`); a valid refresh token in the body is required.
* **Path/query params:** none.
* **Request body (`application/json`)**:

| Field | Type | Required | Constraints |
|---|---|---:|---|
| `refresh` | string | yes | Non-empty refresh JWT; write-only |

**Behaviour:** uses SimpleJWT `TokenRefreshSerializer`. With default `ROTATE_REFRESH_TOKENS=True` and `BLACKLIST_AFTER_ROTATION=True`, the old refresh token is blacklisted and a new refresh token is returned. The new access token has `role` and `email` claims added. If the token's user no longer exists or is inactive, the request fails with `401 invalid_credentials`.

**Success `200 OK`**

```json
{
  "access": "<new jwt access token>",
  "refresh": "<new jwt refresh token>"
}
```

**Errors**

| HTTP | Code | When |
|---:|---|---|
| 400 | `validation_error` | Missing `refresh` field / invalid request shape; details typically `{"refresh": ["This field is required."]}` |
| 401 | `invalid_credentials` | Malformed, expired, already-blacklisted refresh token, or token user missing/inactive; message `"Invalid or expired refresh token."` |
| 429 | `rate_limited` | `auth` throttle exceeded |
| 500 | `internal_error` | Unexpected server error |

> OpenAPI lists `400` for invalid/expired refresh tokens, but the real code returns `401 invalid_credentials` for those; `400` is only the missing/malformed request-shape path. See §7.

---

#### `POST /api/v1/auth/logout`

* **Who can call:** any authenticated user (`IsAuthenticated`, `AuthThrottle`).
* **Headers:** `Authorization: Bearer <valid access token>`.
* **Path/query params:** none.
* **Request body (`application/json`)**:

| Field | Type | Required | Constraints |
|---|---|---:|---|
| `refresh` | string | yes | Refresh JWT to blacklist; write-only |

**Success `204 No Content`** — empty response body.

**Errors**

| HTTP | Code | When |
|---:|---|---|
| 400 | `validation_error` | Missing/blank `refresh` field |
| 401 | `unauthorized` | Missing/invalid/expired access token (JWT authentication) |
| 401 | `invalid_credentials` | Invalid, expired, malformed, or already-blacklisted refresh token; message `"Invalid or expired refresh token."` |
| 429 | `rate_limited` | `auth` throttle exceeded |
| 500 | `internal_error` | Unexpected server error |

> OpenAPI documents `400` for an invalid/expired refresh token; actual code returns `401 invalid_credentials` for that case. See §7.

---

#### `GET /api/v1/auth/me`

* **Who can call:** any authenticated user (`IsAuthenticated`; default throttle classes apply).
* **Path/query params:** none.
* **Request body:** none.

**Success `200 OK`**

```json
{
  "id": "11111111-1111-4111-8111-111111111111",
  "email": "student@example.com",
  "role": "student",
  "created_at": "2026-01-10T09:00:00Z"
}
```

**Errors:** `401 unauthorized` (missing/invalid/expired access token), `429 rate_limited`, `500 internal_error`.

---

### 4.3 Catalog

All catalog endpoints use `IsAdminOrReadOnly`: request must be authenticated + active; reads are allowed to **any** authenticated active role; writes (POST/PATCH/DELETE) are allowed only to role `admin`. Anonymous → `401 unauthorized`; authenticated non-admin on writes → `403 forbidden`. All list endpoints use `StandardPagination` (default 20, max `page_size=100`).

#### `GET /api/v1/universities`

* **Who can call:** any active authenticated user.
* **Query params:**

| Param | Type | Required | Behaviour |
|---|---|---:|---|
| `search` | string | no | Case-insensitive contains on `name` OR `code` |
| `wilaya` | string | no | Case-insensitive contains on `wilaya` |
| `page` | integer | no | Page number (default 1) |
| `page_size` | integer | no | Page size (default 20, max 100) |

* **Ordering:** `name` ascending.
* **Request body:** none.

**Success `200 OK` (paginated envelope)**

```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": "33333333-3333-4333-8333-333333333333",
      "name": "University of Algiers",
      "code": "UALGER",
      "wilaya": "Alger",
      "is_partner": true,
      "created_at": "2026-01-01T08:00:00Z",
      "updated_at": "2026-01-01T08:00:00Z"
    }
  ]
}
```

**Errors:** `401 unauthorized`, `404 not_found` (invalid/out-of-range page), `429 rate_limited`, `500 internal_error`. (`search`/`wilaya`/`page`/`page_size` are implemented but absent from OpenAPI — see §7.)

---

#### `GET /api/v1/specialties`

* **Who can call:** any active authenticated user.
* **Query params:**

| Param | Type | Required | Behaviour |
|---|---|---:|---|
| `search` | string | no | Case-insensitive contains on `name` OR `code` |
| `domain` | string | no | Case-insensitive contains on `domain` |
| `page` | integer | no | Page number |
| `page_size` | integer | no | Page size (max 100) |

* **Ordering:** `name` ascending.
* **Request body:** none.

**Success `200 OK`**

```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": "44444444-4444-4444-8444-444444444444",
      "name": "Computer Science",
      "code": "CS",
      "domain": "Engineering",
      "created_at": "2026-01-01T08:00:00Z",
      "updated_at": "2026-01-01T08:00:00Z"
    }
  ]
}
```

**Errors:** `401 unauthorized`, `404 not_found` (invalid page), `429 rate_limited`, `500 internal_error`. (`search`/`domain`/pagination params absent from OpenAPI — see §7.)

---

#### `GET /api/v1/skills`

* **Who can call:** any active authenticated user.
* **Query params:**

| Param | Type | Required | Behaviour |
|---|---|---:|---|
| `search` | string | no | Case-insensitive contains on `name` OR `category` |
| `category` | string | no | Case-insensitive contains on `category` |
| `page` | integer | no | Page number |
| `page_size` | integer | no | Page size (max 100) |

* **Ordering:** `name` ascending.
* **Request body:** none.

**Success `200 OK`**

```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": "55555555-5555-4555-8555-555555555555",
      "name": "Python",
      "slug": "python",
      "category": "Programming",
      "points": 80,
      "created_at": "2026-01-01T08:00:00Z",
      "updated_at": "2026-01-01T08:00:00Z"
    }
  ]
}
```

**Errors:** `401 unauthorized`, `404 not_found` (invalid page), `429 rate_limited`, `500 internal_error`. (`search`/`category`/pagination params absent from OpenAPI — see §7.)

---

#### `POST /api/v1/skills`

> **⚠️ Currently unreachable in the running API (verified).** `apps/catalog/urls.py` registers the same path `skills` twice: first `SkillListView` (only implements `get`) and only then `SkillCreateView` (implements `post`). Django resolves the **first** matching pattern, so every real `POST /api/v1/skills` is dispatched to `SkillListView`: anonymous → `401 unauthorized`, authenticated non-admin → `403 forbidden`, authenticated admin → **`405 method_not_allowed`**. Verified with an authenticated admin request: `405 {"error":{"code":"method_not_allowed","message":"Méthode «POST» non autorisée.","details":{}}}` (message localized to French). `resolve("/api/v1/skills").url_name == "skill-list"`.
>
> The contract below describes the `SkillCreateView` **as written** and as documented in OpenAPI; it is what clients will get if the routing is fixed (for example by merging GET/POST into one view or using distinct paths). Until then, use `PATCH /api/v1/skills/{skill_id}` for updates and `POST /api/v1/catalog/import` with `type=skills` to create/upsert skills.

* **Who can call (when routed):** admin only (`IsAdminOrReadOnly` write check). Non-admin authenticated → `403 forbidden`; anonymous → `401 unauthorized`.
* **Path/query params:** none.
* **Request body (`application/json`)**:

| Field | Type | Required | Constraints / notes |
|---|---|---:|---|
| `name` | string | yes | 1–200 chars; slug auto-generated from normalized name; duplicate check on slug in serializer and on name/slug in service |
| `category` | string | yes | 1–100 chars |
| `points` | integer | yes | 1–100 |

**Intended success `201 Created` from `SkillCreateView` (not reachable through current URLconf):**

```json
{
  "id": "66666666-6666-4666-8666-666666666666",
  "name": "Django",
  "slug": "django",
  "category": "Framework",
  "points": 70,
  "created_at": "2026-01-01T08:00:00Z",
  "updated_at": "2026-01-01T08:00:00Z"
}
```

**Errors**

| HTTP | Code | When |
|---:|---|---|
| 405 | `method_not_allowed` | **Actual current response for an authenticated admin** due to `SkillListView` shadowing `SkillCreateView` (message localized, e.g. French). Anonymous/non-admin are rejected earlier by `SkillListView`'s permission (`401`/`403`) |
| 400 | `validation_error` | *(Only if routed)* Missing/invalid fields; points out of 1–100; slug already exists caught by `SkillCreateSerializer.validate_name` (`details: {"name": ["A skill with this name already exists."]}`) |
| 401 | `unauthorized` | Anonymous caller (actual, via `SkillListView`'s `IsAdminOrReadOnly`; `SkillCreateView` uses the same permission if routed) |
| 403 | `forbidden` | Authenticated non-admin (actual, via `SkillListView`'s `IsAdminOrReadOnly`; `SkillCreateView` uses the same permission if routed) |
| 409 | `duplicate_entry` | *(Only if routed)* Duplicate name or slug detected by `SkillService.create` (`details: {"name": "..."}` or `{"slug": "..."}`) |
| 429 | `rate_limited` | Default throttle exceeded |
| 500 | `internal_error` | Unexpected server error |

> Actual current behavior detail: because `SkillListView` is selected, its `IsAdminOrReadOnly` permission runs first. Anonymous → `401`, authenticated non-admin → `403`, authenticated admin → `405` (because `SkillListView` has no `post`). This was verified for admin.

---

#### `GET /api/v1/skills/{skill_id}`

* **Who can call:** any active authenticated user.
* **Path params:** `skill_id` (UUID, required).
* **Query params:** none.
* **Request body:** none.

**Success `200 OK`**

```json
{
  "id": "66666666-6666-4666-8666-666666666666",
  "name": "Django",
  "slug": "django",
  "category": "Framework",
  "points": 70,
  "created_at": "2026-01-01T08:00:00Z",
  "updated_at": "2026-01-01T08:00:00Z"
}
```

**Errors:** `401 unauthorized`, `404 not_found` with manual message `"Skill not found."`, `429 rate_limited`, `500 internal_error`.

---

#### `PATCH /api/v1/skills/{skill_id}`

* **Who can call:** admin only.
* **Path params:** `skill_id` (UUID, required).
* **Request body (`application/json`, partial — all fields optional)**:

| Field | Type | Required | Constraints / notes |
|---|---|---:|---|
| `name` | string | no | 1–200; if changed, slug is regenerated and duplicate-checked |
| `category` | string | no | 1–100 |
| `points` | integer | no | 1–100 |

**Success `200 OK`**

```json
{
  "id": "66666666-6666-4666-8666-666666666666",
  "name": "Django REST Framework",
  "slug": "django-rest-framework",
  "category": "Framework",
  "points": 75,
  "created_at": "2026-01-01T08:00:00Z",
  "updated_at": "2026-01-02T09:30:00Z"
}
```

**Errors**

| HTTP | Code | When |
|---:|---|---|
| 400 | `validation_error` | Invalid field values; duplicate slug caught by `SkillUpdateSerializer.validate_name` (`details: {"name": [...]}`) |
| 401 | `unauthorized` | Missing/invalid token |
| 403 | `forbidden` | Non-admin |
| 404 | `not_found` | `"Skill not found."` |
| 409 | `duplicate_entry` | Duplicate name/slug detected by `SkillService.update` (`details: {"name": ...}` or `{"slug": ...}`) |
| 429 | `rate_limited` | Throttle |
| 500 | `internal_error` | Unexpected error |

---

#### `DELETE /api/v1/skills/{skill_id}`

* **Who can call:** admin only.
* **Path params:** `skill_id` (UUID, required).
* **Request body:** none.

**Success `204 No Content`** — empty body.

**Errors**

| HTTP | Code | When |
|---:|---|---|
| 401 | `unauthorized` | Missing/invalid token |
| 403 | `forbidden` | Non-admin |
| 404 | `not_found` | `"Skill not found."` |
| 409 | `resource_in_use` | Skill is referenced by `StudentSkill` or `OfferSkill` (`PROTECT`), details `{"protected_objects": ["student skill: ...", ...]}` |
| 429 | `rate_limited` | Throttle |
| 500 | `internal_error` | Unexpected error |

---

#### `POST /api/v1/catalog/import`

* **Who can call:** admin only. Non-admin → `403 forbidden`; anonymous → `401 unauthorized`.
* **Content type:** `multipart/form-data` only (`MultiPartParser`, `FormParser`); JSON body is not accepted.
* **Path/query params:** none.
* **Form fields:**

| Field | Type | Required | Constraints / notes |
|---|---|---:|---|
| `type` | string | yes | One of `universities`, `specialties`, `skills` |
| `file` | file | yes | Extension `.csv` or `.json`; size ≤ 1 MB (1,048,576 bytes) enforced by serializer; CSV/JSON parsed in service |

**Import rules:** all-or-nothing transaction (`@transaction.atomic`). Universities required columns `code,name,wilaya`, optional `is_partner`; upsert by upper-cased `code`. Specialties required `code,name,domain`; upsert by upper-cased `code`. Skills required `name,category,points` (integer 1–100); upsert by normalized slug of `name`; duplicate keys inside the file are rejected. `is_partner` is true when CSV/JSON value (as string) lowercases to `true`, `1`, or `yes`. File is decoded UTF-8; BOM stripped for UTF-8 BOM.

**Success `200 OK`**

```json
{
  "created": 2,
  "updated": 1,
  "total": 3
}
```

**Errors**

| HTTP | Code | When |
|---:|---|---|
| 400 | `validation_error` | Missing/invalid `type`/`file`, unsupported extension, or file >1 MB (serializer errors under field keys); or import content error caught from `ValueError` with `details: {}` and `message` = `str(exception)` (missing required column, duplicate key in file, invalid points, malformed CSV/JSON, JSON not a list, bad UTF-8, service-level size/type check) |
| 401 | `unauthorized` | Missing/invalid token |
| 403 | `forbidden` | Non-admin |
| 429 | `rate_limited` | Throttle |
| 500 | `internal_error` | Unexpected error |

> OpenAPI documents `413` for oversized files, but the real serializer rejects >1 MB with `400 validation_error` (`details.file`). See §7.

---

### 4.4 Students — profile and skills

All endpoints in this section use `IsStudentProfileOwner` (`has_permission` checks active user with role `student`). Anonymous → `401 unauthorized`; authenticated company/admin → `403 forbidden`. Each view calls `StudentProfileService.get_or_create_profile(user_id)`, so the first call creates an empty `StudentProfile` if missing.

#### `GET /api/v1/students/me`

* **Who can call:** student only (active).
* **Path/query params:** none.
* **Request body:** none.

**Success `200 OK`** (actual payload — **no `skills` key**)

```json
{
  "id": "77777777-7777-4777-8777-777777777777",
  "first_name": "Amina",
  "last_name": "Benali",
  "university": {
    "id": "33333333-3333-4333-8333-333333333333",
    "name": "University of Algiers",
    "code": "UALGER",
    "wilaya": "Alger",
    "is_partner": true,
    "created_at": "2026-01-01T08:00:00Z",
    "updated_at": "2026-01-01T08:00:00Z"
  },
  "specialty": {
    "id": "44444444-4444-4444-8444-444444444444",
    "name": "Computer Science",
    "code": "CS",
    "domain": "Engineering",
    "created_at": "2026-01-01T08:00:00Z",
    "updated_at": "2026-01-01T08:00:00Z"
  },
  "level": "M1",
  "graduation_year": 2027,
  "phone": "0555123456",
  "bio": "Backend developer interested in Django.",
  "github_username": "octocat",
  "github_synced_at": "2026-01-15T10:00:00Z",
  "created_at": "2026-01-10T09:00:00Z",
  "updated_at": "2026-01-15T10:00:00Z"
}
```

**Errors:** `401 unauthorized`, `403 forbidden` (non-student), `429 rate_limited`, `500 internal_error`. A new profile has empty strings/`null` values for optional fields.

---

#### `PATCH /api/v1/students/me`

* **Who can call:** student only (active).
* **Path/query params:** none.
* **Request body (`application/json`, partial)**:

| Field | Type | Required | Constraints / notes |
|---|---|---:|---|
| `first_name` | string | no | ≤100 chars; blank allowed |
| `last_name` | string | no | ≤100 chars; blank allowed |
| `university_id` | UUID string or `null` | no | Must reference an existing `University`; `null` clears it |
| `specialty_id` | UUID string or `null` | no | Must reference an existing `Specialty`; `null` clears it |
| `level` | string | no | One of `L1`, `L2`, `L3`, `M1`, `M2`, `ING1`, `ING2`, `ING3`, `ING4`, `ING5`, `DOCTORATE`, or `""` |
| `graduation_year` | integer or `null` | no | 2000–2040 |
| `phone` | string | no | ≤20 chars; when non-empty must match `^(\+213|0)[567]\d{8}$`; blank allowed |
| `bio` | string | no | ≤1000 chars; blank allowed |

* **Read-only/ignored:** `id`, `github_username`, `github_synced_at`, `skills`, `created_at`, `updated_at` are not writable here (GitHub fields are changed through the GitHub endpoint). Unknown `university_id`/`specialty_id` returns `409 invalid_reference`.

**Success `200 OK`** — updated `StudentProfile` payload (same shape as GET, omits `skills`):

```json
{
  "id": "77777777-7777-4777-8777-777777777777",
  "first_name": "Amina",
  "last_name": "Benali",
  "university": {
    "id": "33333333-3333-4333-8333-333333333333",
    "name": "University of Algiers",
    "code": "UALGER",
    "wilaya": "Alger",
    "is_partner": true,
    "created_at": "2026-01-01T08:00:00Z",
    "updated_at": "2026-01-01T08:00:00Z"
  },
  "specialty": null,
  "level": "M1",
  "graduation_year": 2027,
  "phone": "0555123456",
  "bio": "Backend developer interested in Django.",
  "github_username": "",
  "github_synced_at": null,
  "created_at": "2026-01-10T09:00:00Z",
  "updated_at": "2026-01-16T11:00:00Z"
}
```

**Errors**

| HTTP | Code | When |
|---:|---|---|
| 400 | `validation_error` | Invalid type/format/value (bad phone, level, year, invalid UUID) with field details |
| 401 | `unauthorized` | Missing/invalid token |
| 403 | `forbidden` | Non-student |
| 409 | `invalid_reference` | Unknown `university_id` (`details: {"university_id": "University not found."}`) or `specialty_id` (`details: {"specialty_id": "Specialty not found."}`) |
| 429 | `rate_limited` | Throttle |
| 500 | `internal_error` | Unexpected error |

---

#### `GET /api/v1/students/me/skills`

* **Who can call:** student only (active).
* **Path/query params:** none.
* **Request body:** none.

**Success `200 OK`** — a **plain JSON array of `Skill` objects** ordered by skill name (actual code uses `SkillSerializer(skills, many=True)`; it does **not** return `{ "skill_ids": [...] }`):

```json
[
  {
    "id": "66666666-6666-4666-8666-666666666666",
    "name": "Django",
    "slug": "django",
    "category": "Framework",
    "points": 70,
    "created_at": "2026-01-01T08:00:00Z",
    "updated_at": "2026-01-01T08:00:00Z"
  },
  {
    "id": "55555555-5555-4555-8555-555555555555",
    "name": "Python",
    "slug": "python",
    "category": "Programming",
    "points": 80,
    "created_at": "2026-01-01T08:00:00Z",
    "updated_at": "2026-01-01T08:00:00Z"
  }
]
```

**Errors:** `401 unauthorized`, `403 forbidden`, `429 rate_limited`, `500 internal_error`.

> OpenAPI documents response schema `StudentSkillList` (object with `skill_ids`) for this endpoint; the real response is an array of `Skill`. See §7.

---

#### `PUT /api/v1/students/me/skills`

* **Who can call:** student only (active).
* **Path/query params:** none.
* **Request body (`application/json`)**:

| Field | Type | Required | Constraints / notes |
|---|---|---:|---|
| `skill_ids` | array of UUID strings | yes | May be `[]` to clear all skills. Duplicate IDs are ignored (set semantics). Every ID must exist in catalog `Skill`, otherwise the whole request fails with `400 validation_error` and no changes are made. Replacement is atomic inside a transaction. |

**Success `200 OK`** — replacement result as a **plain JSON array of `Skill` objects** (same shape as GET):

```json
[
  {
    "id": "55555555-5555-4555-8555-555555555555",
    "name": "Python",
    "slug": "python",
    "category": "Programming",
    "points": 80,
    "created_at": "2026-01-01T08:00:00Z",
    "updated_at": "2026-01-01T08:00:00Z"
  }
]
```

**Errors**

| HTTP | Code | When |
|---:|---|---|
| 400 | `validation_error` | Missing `skill_ids` (`details: {"skill_ids": ["This field is required."]}`), invalid UUID item, or unknown skill IDs: manual response message `"Invalid skill IDs: <ids>"`, details `{}` (no DB changes) |
| 401 | `unauthorized` | Missing/invalid token |
| 403 | `forbidden` | Non-student |
| 429 | `rate_limited` | Throttle |
| 500 | `internal_error` | Unexpected error |

> OpenAPI documents response schema `StudentSkillList` for this endpoint too; the real response is an array of `Skill`. See §7.

---

### 4.5 Students — CV education

All CV endpoints require active student role. List endpoints return **plain arrays**, not paginated envelopes. Detail endpoints only find items belonging to the current student; another student's item or a missing ID returns `404 not_found` with the manual message shown below. `POST`/`PATCH` run both serializer validation and service date-order validation; DB `CheckConstraint` also enforces date order.

#### `GET /api/v1/students/me/cv/educations`

* **Who can call:** student only (active).
* **Path/query params:** none.
* **Request body:** none.
* **Ordering:** `start_date` descending (`-start_date`).

**Success `200 OK`**

```json
[
  {
    "id": "88888888-8888-4888-8888-888888888888",
    "institution": "USTHB",
    "degree": "Licence",
    "field": "Computer Science",
    "start_date": "2022-09-01",
    "end_date": "2025-06-30",
    "description": "Core computer science curriculum.",
    "created_at": "2026-01-10T09:05:00Z",
    "updated_at": "2026-01-10T09:05:00Z"
  }
]
```

**Errors:** `401 unauthorized`, `403 forbidden`, `429 rate_limited`, `500 internal_error`.

---

#### `POST /api/v1/students/me/cv/educations`

* **Who can call:** student only (active).
* **Path/query params:** none.
* **Request body (`application/json`)**:

| Field | Type | Required | Constraints / notes |
|---|---|---:|---|
| `institution` | string | yes | 1–200 chars |
| `degree` | string | yes | 1–200 chars |
| `field` | string | yes | 1–200 chars |
| `start_date` | date `YYYY-MM-DD` | yes | |
| `end_date` | date or `null` | no | If provided must be ≥ `start_date` |
| `description` | string | no | Blank allowed |

**Success `201 Created`**

```json
{
  "id": "88888888-8888-4888-8888-888888888888",
  "institution": "USTHB",
  "degree": "Licence",
  "field": "Computer Science",
  "start_date": "2022-09-01",
  "end_date": "2025-06-30",
  "description": "Core computer science curriculum.",
  "created_at": "2026-01-10T09:05:00Z",
  "updated_at": "2026-01-10T09:05:00Z"
}
```

**Errors**

| HTTP | Code | When |
|---:|---|---|
| 400 | `validation_error` | Missing/invalid field; or `end_date < start_date` raised by service: message `"Validation failed."`, details `{"end_date": "End date cannot be before start date."}` |
| 401 | `unauthorized` | Missing/invalid token |
| 403 | `forbidden` | Non-student |
| 429 | `rate_limited` | Throttle |
| 500 | `internal_error` | Unexpected error |

---

#### `GET /api/v1/students/me/cv/educations/{education_id}`

* **Who can call:** student only (active), own item.
* **Path params:** `education_id` (UUID, required).
* **Query params/body:** none.

**Success `200 OK`**

```json
{
  "id": "88888888-8888-4888-8888-888888888888",
  "institution": "USTHB",
  "degree": "Licence",
  "field": "Computer Science",
  "start_date": "2022-09-01",
  "end_date": "2025-06-30",
  "description": "Core computer science curriculum.",
  "created_at": "2026-01-10T09:05:00Z",
  "updated_at": "2026-01-10T09:05:00Z"
}
```

**Errors:** `401 unauthorized`, `403 forbidden`, `404 not_found` (`"Education not found."`), `429 rate_limited`, `500 internal_error`.

---

#### `PATCH /api/v1/students/me/cv/educations/{education_id}`

* **Who can call:** student only (active), own item.
* **Path params:** `education_id` (UUID, required).
* **Request body (`application/json`, partial — all fields optional)**:

| Field | Type | Required | Constraints / notes |
|---|---|---:|---|
| `institution` | string | no | 1–200 chars |
| `degree` | string | no | 1–200 chars |
| `field` | string | no | 1–200 chars |
| `start_date` | date | no | Date order rechecked against existing `end_date` |
| `end_date` | date or `null` | no | If resulting `end_date` < resulting `start_date` → 400 |
| `description` | string | no | Blank allowed |

**Success `200 OK`**

```json
{
  "id": "88888888-8888-4888-8888-888888888888",
  "institution": "USTHB",
  "degree": "Master",
  "field": "Computer Science",
  "start_date": "2025-09-01",
  "end_date": null,
  "description": "Currently enrolled.",
  "created_at": "2026-01-10T09:05:00Z",
  "updated_at": "2026-01-20T14:00:00Z"
}
```

**Errors**

| HTTP | Code | When |
|---:|---|---|
| 400 | `validation_error` | Field validation error; or date-order violation `details: {"end_date": "End date cannot be before start date."}` |
| 401 | `unauthorized` | Missing/invalid token |
| 403 | `forbidden` | Non-student |
| 404 | `not_found` | `"Education not found."` (missing or belongs to another student) |
| 429 | `rate_limited` | Throttle |
| 500 | `internal_error` | Unexpected error |

---

#### `DELETE /api/v1/students/me/cv/educations/{education_id}`

* **Who can call:** student only (active), own item.
* **Path params:** `education_id` (UUID, required).
* **Request body:** none.

**Success `204 No Content`** — empty body.

**Errors:** `401 unauthorized`, `403 forbidden`, `404 not_found` (`"Education not found."`), `429 rate_limited`, `500 internal_error`.

---

### 4.6 Students — CV experience

#### `GET /api/v1/students/me/cv/experiences`

* **Who can call:** student only (active).
* **Path/query params/body:** none.
* **Ordering:** `start_date` descending.

**Success `200 OK`**

```json
[
  {
    "id": "99999999-9999-4999-8999-999999999999",
    "title": "Backend Intern",
    "organization": "Example Co",
    "start_date": "2024-06-01",
    "end_date": "2024-08-31",
    "description": "Built REST APIs with Django.",
    "created_at": "2026-01-10T09:10:00Z",
    "updated_at": "2026-01-10T09:10:00Z"
  }
]
```

**Errors:** `401 unauthorized`, `403 forbidden`, `429 rate_limited`, `500 internal_error`.

---

#### `POST /api/v1/students/me/cv/experiences`

* **Who can call:** student only (active).
* **Path/query params:** none.
* **Request body (`application/json`)**:

| Field | Type | Required | Constraints / notes |
|---|---|---:|---|
| `title` | string | yes | 1–200 chars |
| `organization` | string | yes | 1–200 chars |
| `start_date` | date | yes | |
| `end_date` | date or `null` | no | If provided must be ≥ `start_date` |
| `description` | string | no | Blank allowed |

**Success `201 Created`**

```json
{
  "id": "99999999-9999-4999-8999-999999999999",
  "title": "Backend Intern",
  "organization": "Example Co",
  "start_date": "2024-06-01",
  "end_date": "2024-08-31",
  "description": "Built REST APIs with Django.",
  "created_at": "2026-01-10T09:10:00Z",
  "updated_at": "2026-01-10T09:10:00Z"
}
```

**Errors**

| HTTP | Code | When |
|---:|---|---|
| 400 | `validation_error` | Missing/invalid field; or `end_date < start_date` with message `"Validation failed."`, details `{"end_date": "End date cannot be before start date."}` |
| 401 | `unauthorized` | Missing/invalid token |
| 403 | `forbidden` | Non-student |
| 429 | `rate_limited` | Throttle |
| 500 | `internal_error` | Unexpected error |

---

#### `GET /api/v1/students/me/cv/experiences/{experience_id}`

* **Who can call:** student only (active), own item.
* **Path params:** `experience_id` (UUID, required).
* **Query params/body:** none.

**Success `200 OK`**

```json
{
  "id": "99999999-9999-4999-8999-999999999999",
  "title": "Backend Intern",
  "organization": "Example Co",
  "start_date": "2024-06-01",
  "end_date": "2024-08-31",
  "description": "Built REST APIs with Django.",
  "created_at": "2026-01-10T09:10:00Z",
  "updated_at": "2026-01-10T09:10:00Z"
}
```

**Errors:** `401 unauthorized`, `403 forbidden`, `404 not_found` (`"Experience not found."`), `429 rate_limited`, `500 internal_error`.

---

#### `PATCH /api/v1/students/me/cv/experiences/{experience_id}`

* **Who can call:** student only (active), own item.
* **Path params:** `experience_id` (UUID, required).
* **Request body (`application/json`, partial — all fields optional):** `title` (1–200), `organization` (1–200), `start_date`, `end_date` (nullable; date order rechecked), `description` (blank allowed).

**Success `200 OK`**

```json
{
  "id": "99999999-9999-4999-8999-999999999999",
  "title": "Software Engineering Intern",
  "organization": "Example Co",
  "start_date": "2024-06-01",
  "end_date": null,
  "description": "Extended internship.",
  "created_at": "2026-01-10T09:10:00Z",
  "updated_at": "2026-01-21T10:00:00Z"
}
```

**Errors**

| HTTP | Code | When |
|---:|---|---|
| 400 | `validation_error` | Field error; or date-order violation `details: {"end_date": "End date cannot be before start date."}` |
| 401 | `unauthorized` | Missing/invalid token |
| 403 | `forbidden` | Non-student |
| 404 | `not_found` | `"Experience not found."` (missing or not owned) |
| 429 | `rate_limited` | Throttle |
| 500 | `internal_error` | Unexpected error |

---

#### `DELETE /api/v1/students/me/cv/experiences/{experience_id}`

* **Who can call:** student only (active), own item.
* **Path params:** `experience_id` (UUID, required).
* **Request body:** none.

**Success `204 No Content`** — empty body.

**Errors:** `401 unauthorized`, `403 forbidden`, `404 not_found` (`"Experience not found."`), `429 rate_limited`, `500 internal_error`.

---

### 4.7 Students — CV projects

#### `GET /api/v1/students/me/cv/projects`

* **Who can call:** student only (active).
* **Path/query params/body:** none.
* **Ordering:** `created_at` descending.

**Success `200 OK`**

```json
[
  {
    "id": "aaaaaaaa-1111-4111-8111-aaaaaaaaaaaa",
    "title": "Internship Portal",
    "description": "A Django REST API for internship applications.",
    "url": "https://example.com/projects/portal",
    "created_at": "2026-01-10T09:15:00Z",
    "updated_at": "2026-01-10T09:15:00Z"
  }
]
```

**Errors:** `401 unauthorized`, `403 forbidden`, `429 rate_limited`, `500 internal_error`.

---

#### `POST /api/v1/students/me/cv/projects`

* **Who can call:** student only (active).
* **Path/query params:** none.
* **Request body (`application/json`)**:

| Field | Type | Required | Constraints / notes |
|---|---|---:|---|
| `title` | string | yes | 1–200 chars |
| `description` | string | yes | Non-blank text |
| `url` | URL string | no | ≤200 chars; must be a valid URL when provided; blank allowed |

**Success `201 Created`**

```json
{
  "id": "aaaaaaaa-1111-4111-8111-aaaaaaaaaaaa",
  "title": "Internship Portal",
  "description": "A Django REST API for internship applications.",
  "url": "https://example.com/projects/portal",
  "created_at": "2026-01-10T09:15:00Z",
  "updated_at": "2026-01-10T09:15:00Z"
}
```

**Errors**

| HTTP | Code | When |
|---:|---|---|
| 400 | `validation_error` | Missing/blank/invalid field (e.g. invalid URL, blank description) |
| 401 | `unauthorized` | Missing/invalid token |
| 403 | `forbidden` | Non-student |
| 429 | `rate_limited` | Throttle |
| 500 | `internal_error` | Unexpected error |

---

#### `GET /api/v1/students/me/cv/projects/{project_id}`

* **Who can call:** student only (active), own item.
* **Path params:** `project_id` (UUID, required).
* **Query params/body:** none.

**Success `200 OK`**

```json
{
  "id": "aaaaaaaa-1111-4111-8111-aaaaaaaaaaaa",
  "title": "Internship Portal",
  "description": "A Django REST API for internship applications.",
  "url": "https://example.com/projects/portal",
  "created_at": "2026-01-10T09:15:00Z",
  "updated_at": "2026-01-10T09:15:00Z"
}
```

**Errors:** `401 unauthorized`, `403 forbidden`, `404 not_found` (`"Project not found."`), `429 rate_limited`, `500 internal_error`.

---

#### `PATCH /api/v1/students/me/cv/projects/{project_id}`

* **Who can call:** student only (active), own item.
* **Path params:** `project_id` (UUID, required).
* **Request body (`application/json`, partial — all fields optional):** `title` (1–200), `description` (non-blank), `url` (URL ≤200, blank allowed).

**Success `200 OK`**

```json
{
  "id": "aaaaaaaa-1111-4111-8111-aaaaaaaaaaaa",
  "title": "Internship Portal v2",
  "description": "Updated Django REST API.",
  "url": "https://example.com/projects/portal-v2",
  "created_at": "2026-01-10T09:15:00Z",
  "updated_at": "2026-01-22T12:00:00Z"
}
```

**Errors:** `400 validation_error`, `401 unauthorized`, `403 forbidden`, `404 not_found` (`"Project not found."`), `429 rate_limited`, `500 internal_error`.

---

#### `DELETE /api/v1/students/me/cv/projects/{project_id}`

* **Who can call:** student only (active), own item.
* **Path params:** `project_id` (UUID, required).
* **Request body:** none.

**Success `204 No Content`** — empty body.

**Errors:** `401 unauthorized`, `403 forbidden`, `404 not_found` (`"Project not found."`), `429 rate_limited`, `500 internal_error`.

---

### 4.8 Students — CV languages

#### `GET /api/v1/students/me/cv/languages`

* **Who can call:** student only (active).
* **Path/query params/body:** none.
* **Ordering:** `name` ascending.

**Success `200 OK`**

```json
[
  {
    "id": "bbbbbbbb-1111-4111-8111-bbbbbbbbbbbb",
    "name": "Arabic",
    "level": "NATIVE",
    "created_at": "2026-01-10T09:20:00Z",
    "updated_at": "2026-01-10T09:20:00Z"
  }
]
```

**Errors:** `401 unauthorized`, `403 forbidden`, `429 rate_limited`, `500 internal_error`.

---

#### `POST /api/v1/students/me/cv/languages`

* **Who can call:** student only (active).
* **Path/query params:** none.
* **Request body (`application/json`)**:

| Field | Type | Required | Constraints / notes |
|---|---|---:|---|
| `name` | string | yes | 1–100 chars; unique per student case-insensitively |
| `level` | string | yes | One of `A1`, `A2`, `B1`, `B2`, `C1`, `C2`, `NATIVE` |

**Success `201 Created`**

```json
{
  "id": "bbbbbbbb-1111-4111-8111-bbbbbbbbbbbb",
  "name": "Arabic",
  "level": "NATIVE",
  "created_at": "2026-01-10T09:20:00Z",
  "updated_at": "2026-01-10T09:20:00Z"
}
```

**Errors**

| HTTP | Code | When |
|---:|---|---|
| 400 | `validation_error` | Missing/invalid field or invalid `level` |
| 401 | `unauthorized` | Missing/invalid token |
| 403 | `forbidden` | Non-student |
| 409 | `duplicate_entry` | Same language name (case-insensitive) already exists for this student; message `"An entry with this identifier already exists."`, details `{"name": "<trimmed name>"}` |
| 429 | `rate_limited` | Throttle |
| 500 | `internal_error` | Unexpected error |

---

#### `GET /api/v1/students/me/cv/languages/{language_id}`

* **Who can call:** student only (active), own item.
* **Path params:** `language_id` (UUID, required).
* **Query params/body:** none.

**Success `200 OK`**

```json
{
  "id": "bbbbbbbb-1111-4111-8111-bbbbbbbbbbbb",
  "name": "Arabic",
  "level": "NATIVE",
  "created_at": "2026-01-10T09:20:00Z",
  "updated_at": "2026-01-10T09:20:00Z"
}
```

**Errors:** `401 unauthorized`, `403 forbidden`, `404 not_found` (`"Language not found."`), `429 rate_limited`, `500 internal_error`.

---

#### `PATCH /api/v1/students/me/cv/languages/{language_id}`

* **Who can call:** student only (active), own item.
* **Path params:** `language_id` (UUID, required).
* **Request body (`application/json`, partial):** `name` (1–100, unique per student case-insensitively), `level` (enum above).

**Success `200 OK`**

```json
{
  "id": "bbbbbbbb-1111-4111-8111-bbbbbbbbbbbb",
  "name": "French",
  "level": "C1",
  "created_at": "2026-01-10T09:20:00Z",
  "updated_at": "2026-01-23T15:00:00Z"
}
```

**Errors**

| HTTP | Code | When |
|---:|---|---|
| 400 | `validation_error` | Invalid name/level |
| 401 | `unauthorized` | Missing/invalid token |
| 403 | `forbidden` | Non-student |
| 404 | `not_found` | `"Language not found."` (missing or not owned) |
| 409 | `duplicate_entry` | Renaming to a name already used by another language of the same student; details `{"name": "..."}` |
| 429 | `rate_limited` | Throttle |
| 500 | `internal_error` | Unexpected error |

---

#### `DELETE /api/v1/students/me/cv/languages/{language_id}`

* **Who can call:** student only (active), own item.
* **Path params:** `language_id` (UUID, required).
* **Request body:** none.

**Success `204 No Content`** — empty body.

**Errors:** `401 unauthorized`, `403 forbidden`, `404 not_found` (`"Language not found."`), `429 rate_limited`, `500 internal_error`.

---

### 4.9 Students — GitHub integration

All GitHub endpoints require active **student** role (`IsStudent` from accounts permissions). Each calls `StudentProfileService.get_or_create_profile`, so a profile is created on first access. The client never fetches private data; `GITHUB_TOKEN` is optional server-side config and is never logged.

#### `GET /api/v1/students/me/github`

* **Who can call:** student only (active).
* **Path/query params/body:** none.
* **Behaviour:** reads only the database cache (`GithubSnapshot` + profile fields); **never calls GitHub**.

**Success `200 OK`** (populated cached snapshot)

```json
{
  "username": "octocat",
  "synced_at": "2026-01-15T10:00:00Z",
  "repos": [
    {
      "name": "alpha",
      "description": "Example repository",
      "url": "https://github.com/octocat/alpha",
      "language": "Python",
      "stars": 12,
      "updated_at": "2026-01-10T00:00:00Z"
    }
  ],
  "top_languages": [
    { "language": "Python", "count": 2 }
  ],
  "fetched_at": "2026-01-15T10:00:00Z",
  "stale": false
}
```

If no snapshot exists, the same 200 shape is returned with `synced_at: null` (unless previously synced), `repos: []`, `top_languages: []`, `fetched_at: null`, `stale: false`, and `username` equal to the stored username or `""`.

**Errors:** `401 unauthorized`, `403 forbidden` (non-student), `429 rate_limited`, `500 internal_error`.

---

#### `PUT /api/v1/students/me/github`

* **Who can call:** student only (active).
* **Path/query params:** none.
* **Request body (`application/json`)**:

| Field | Type | Required | Constraints / notes |
|---|---|---:|---|
| `username` | string | yes | May be blank (`""`) to clear. Non-empty must match `^[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*$` and be ≤39 chars (letters, digits, single hyphens; no leading/trailing hyphen). DRF trims surrounding whitespace. |

**Behaviour:** invalid format → `400 validation_error` message `"Invalid GitHub username."`, details `{"username": "Invalid GitHub username."}`. Clearing (`""`) or changing to a different username deletes the existing snapshot and resets `github_synced_at = null` inside a transaction. Submitting the same username is a no-op. This endpoint does **not** call GitHub; the response is the cached payload (empty arrays/no fetched_at after a change).

**Success `200 OK`** (after setting/changing to a new username)

```json
{
  "username": "octo-cat",
  "synced_at": null,
  "repos": [],
  "top_languages": [],
  "fetched_at": null,
  "stale": false
}
```

After clearing, `username` is `""` and all other fields are as above. Submitting the unchanged username returns the existing cached snapshot payload.

**Errors**

| HTTP | Code | When |
|---:|---|---|
| 400 | `validation_error` | Missing `username` field; or invalid GitHub username format/length (`message: "Invalid GitHub username."`, `details: {"username": "Invalid GitHub username."}`) |
| 401 | `unauthorized` | Missing/invalid token |
| 403 | `forbidden` | Non-student |
| 429 | `rate_limited` | Throttle |
| 500 | `internal_error` | Unexpected error |

---

#### `POST /api/v1/students/me/github/refresh`

* **Who can call:** student only (active).
* **Path/query params:** none.
* **Request body:** none (view ignores body; `request=None`).

**Behaviour and cache/fallback rules:**

1. If no username is set → `422 business_rule_violation`, message `"No GitHub username is set."`, details `{"username": "No GitHub username is set."}`.
2. If stored username fails format validation → `400 validation_error` `"Invalid GitHub username."` (defensive check; normally prevented by PUT).
3. Cache TTL = `GITHUB_CACHE_TTL_SECONDS` (default `300` seconds). If a snapshot exists and `(now - snapshot.fetched_at) < TTL`, return it immediately without calling GitHub (`stale: false`).
4. Otherwise call GitHub `GET https://api.github.com/users/{username}/repos?per_page=100&sort=updated` with timeout `GITHUB_API_TIMEOUT_SECONDS` (default 10 s), sending `If-None-Match` ETag if a snapshot exists.
   * `200`: normalize repos, compute top languages, upsert snapshot and set `profile.github_synced_at = now` in one transaction; return fresh payload (`stale: false`).
   * `304 Not Modified`: update snapshot `fetched_at = now` only (`synced_at` unchanged); return payload (`stale: false`). If no snapshot exists, `503 external_service_error` message `"GitHub data is temporarily unavailable."`.
   * `404` GitHub user not found: `404 not_found` (message from `Http404` is replaced by the uniform handler to `"The requested resource was not found."`).
   * Rate limited (HTTP 403/429), unavailable (network error/timeout/other non-200/304/404 status, invalid JSON, non-list payload):
     * if a snapshot exists → return old snapshot with `stale: true` and `200 OK` (snapshot not modified);
     * if no snapshot exists → `503 external_service_error`, message `"GitHub is temporarily unavailable."`.

**Success `200 OK`** (fresh fetch; stale fallback uses same shape with `"stale": true` and old `fetched_at`)

```json
{
  "username": "octocat",
  "synced_at": "2026-01-15T10:00:00Z",
  "repos": [
    {
      "name": "alpha",
      "description": "Example repository",
      "url": "https://github.com/octocat/alpha",
      "language": "Python",
      "stars": 12,
      "updated_at": "2026-01-10T00:00:00Z"
    }
  ],
  "top_languages": [
    { "language": "Python", "count": 2 }
  ],
  "fetched_at": "2026-01-15T10:00:00Z",
  "stale": false
}
```

**Errors**

| HTTP | Code | When |
|---:|---|---|
| 400 | `validation_error` | Defensive invalid stored username check |
| 401 | `unauthorized` | Missing/invalid access token |
| 403 | `forbidden` | Non-student |
| 404 | `not_found` | GitHub reports user not found (message is the handler's generic 404 message) |
| 422 | `business_rule_violation` | No GitHub username set (`"No GitHub username is set."`, details `{"username": "No GitHub username is set."}`) |
| 429 | `rate_limited` | API throttle exceeded (not GitHub rate limit; GitHub rate limit is handled as fallback above) |
| 500 | `internal_error` | Unexpected server error |
| 503 | `external_service_error` | GitHub unavailable/rate limited with no cached snapshot, or unexpected 304 with no snapshot |

---

### 4.10 Companies

Both endpoints use `IsCompanyProfileOwner`, whose permission check is `accounts.permissions.IsCompany`: active user with role `company`. A student/admin gets `403 forbidden`; anonymous gets `401 unauthorized`. The profile is created automatically on first access (`get_or_create`).

#### `GET /api/v1/companies/me`

* **Who can call:** company only (active).
* **Path/query params/body:** none.

**Success `200 OK`**

```json
{
  "id": "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
  "name": "Example Tech SARL",
  "sector": "Software",
  "wilaya": "Alger",
  "description": "We build web applications.",
  "website": "https://example.com",
  "logo_url": "https://example.com/logo.png",
  "created_at": "2026-01-10T09:00:00Z",
  "updated_at": "2026-01-10T09:00:00Z"
}
```

If the profile was just created, string fields are `""`, URL fields are `""`, and timestamps are creation time.

**Errors:** `401 unauthorized`, `403 forbidden`, `429 rate_limited`, `500 internal_error`.

---

#### `PATCH /api/v1/companies/me`

* **Who can call:** company only (active).
* **Path/query params:** none.
* **Request body (`application/json`, partial — all fields optional):**

| Field | Type | Required | Constraints / notes |
|---|---|---:|---|
| `name` | string | no | ≤200 chars; blank allowed |
| `sector` | string | no | ≤200 chars; blank allowed |
| `wilaya` | string | no | ≤100 chars; blank allowed |
| `description` | string | no | Blank allowed |
| `website` | URL string | no | ≤200 chars; blank allowed; validated as URL when non-empty |
| `logo_url` | URL string | no | ≤200 chars; blank allowed; validated as URL when non-empty |

`id`, `is_verified`, `created_at`, `updated_at`, and `user` are not writable through this endpoint. (`is_verified` is not in any serializer response either.)

**Success `200 OK`**

```json
{
  "id": "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
  "name": "Example Tech SARL",
  "sector": "Software and Cloud",
  "wilaya": "Alger",
  "description": "We build web applications and APIs.",
  "website": "https://example.com",
  "logo_url": "https://example.com/logo-v2.png",
  "created_at": "2026-01-10T09:00:00Z",
  "updated_at": "2026-01-12T13:45:00Z"
}
```

**Errors**

| HTTP | Code | When |
|---:|---|---|
| 400 | `validation_error` | Invalid URL/length/type with field details |
| 401 | `unauthorized` | Missing/invalid access token |
| 403 | `forbidden` | Non-company user |
| 429 | `rate_limited` | Throttle |
| 500 | `internal_error` | Unexpected error |

---

### 4.11 Offers — student

All endpoints in this subsection require active role `student` (`offers.permissions.IsStudent`). `match_score` is computed per returned offer from the student's current skills and the offer's skills (see §7 / WORKFLOWS).

#### `GET /api/v1/offers`

* **Who can call:** student only (active).
* **Path params:** none.
* **Query params:**

| Param | Type | Required | Behaviour |
|---|---|---:|---|
| `type` | string | no | Exact match on `STAGE` or `PFE`; any other value simply matches no rows (no 400) |
| `wilaya` | string | no | Case-insensitive exact match (`wilaya__iexact`) |
| `is_remote` | string | no | If the parameter is present, value `true` (case-insensitive, after `.lower()=="true"`) → `true`; **any other present value → `false`** |
| `search` | string | no | Case-insensitive contains on `title` OR `description` OR `company.name` |
| `skills` | string | no | Comma-separated skill UUIDs; offer must have **any** of them (duplicates removed via `distinct`) |
| `page` | integer | no | Page number (default 1) |
| `page_size` | integer | no | Page size (default 20, max 100) |

* **Visibility:** only `status=PUBLISHED`, `deadline >= today` (Africa/Algiers local date), and:
  * unrestricted (`is_restricted=false`) offers; or
  * restricted offers whose `allowed_universities` includes the student's `university_id`.
  * A student with no university sees only unrestricted offers.
* **Ordering:** newest first (`-created_at`).
* **Request body:** none.

**Success `200 OK`** — paginated envelope (`StudentOfferList` items; excludes `allowed_universities`, includes `match_score`):

```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": "dddddddd-dddd-4ddd-8ddd-dddddddddddd",
      "title": "Backend Intern",
      "description": "Work on Django REST APIs.",
      "type": "STAGE",
      "duration_months": 6,
      "wilaya": "Alger",
      "is_remote": false,
      "deadline": "2026-12-31",
      "status": "PUBLISHED",
      "is_restricted": true,
      "company": {
        "id": "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
        "name": "Example Tech SARL",
        "wilaya": "Alger",
        "logo_url": "https://example.com/logo.png"
      },
      "skills": [
        { "id": "55555555-5555-4555-8555-555555555555", "name": "Python", "points": 80 },
        { "id": "66666666-6666-4666-8666-666666666666", "name": "Django", "points": 70 }
      ],
      "match_score": "75.33",
      "created_at": "2026-01-12T10:00:00Z"
    }
  ]
}
```

`match_score` is a decimal string with 2 decimal places, or `null` when the offer has no skills.

**Errors**

| HTTP | Code | When |
|---:|---|---|
| 401 | `unauthorized` | Missing/invalid access token |
| 403 | `forbidden` | Non-student |
| 404 | `not_found` | Invalid/out-of-range `page` (DRF pagination) |
| 429 | `rate_limited` | Throttle |
| 500 | `internal_error` | Unexpected error, including a student user with **no `StudentProfile`** (`StudentProfile.objects.get` raises `DoesNotExist`; the list view does not create the profile) |

---

#### `GET /api/v1/offers/{offer_id}`

* **Who can call:** active authenticated student with a visible offer, or the active company that owns the offer. Enforced inside `InternshipOfferService.get_offer_detail`, **not** by the declared permission class (see §7).
* **Path params:** `offer_id` (UUID, required).
* **Query params/body:** none.

**Student branch (`StudentOfferList`; same fields as a list item, with `match_score`, no `allowed_universities`):**

```json
{
  "id": "dddddddd-dddd-4ddd-8ddd-dddddddddddd",
  "title": "Backend Intern",
  "description": "Work on Django REST APIs.",
  "type": "STAGE",
  "duration_months": 6,
  "wilaya": "Alger",
  "is_remote": false,
  "deadline": "2026-12-31",
  "status": "PUBLISHED",
  "is_restricted": true,
  "company": {
    "id": "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
    "name": "Example Tech SARL",
    "wilaya": "Alger",
    "logo_url": "https://example.com/logo.png"
  },
  "skills": [
    { "id": "55555555-5555-4555-8555-555555555555", "name": "Python", "points": 80 }
  ],
  "match_score": "80.00",
  "created_at": "2026-01-12T10:00:00Z"
}
```

**Owning company branch (`InternshipOfferDetail`; includes `allowed_universities`, no `match_score`):**

```json
{
  "id": "dddddddd-dddd-4ddd-8ddd-dddddddddddd",
  "title": "Backend Intern",
  "description": "Work on Django REST APIs.",
  "type": "STAGE",
  "duration_months": 6,
  "wilaya": "Alger",
  "is_remote": false,
  "deadline": "2026-12-31",
  "status": "PUBLISHED",
  "is_restricted": true,
  "company": {
    "id": "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
    "name": "Example Tech SARL",
    "wilaya": "Alger",
    "logo_url": "https://example.com/logo.png"
  },
  "skills": [
    { "id": "55555555-5555-4555-8555-555555555555", "name": "Python", "points": 80 }
  ],
  "allowed_universities": [
    {
      "id": "33333333-3333-4333-8333-333333333333",
      "name": "University of Algiers",
      "code": "UALGER",
      "wilaya": "Alger",
      "is_partner": true
    }
  ],
  "created_at": "2026-01-12T10:00:00Z",
  "updated_at": "2026-01-12T10:00:00Z"
}
```

Student sees the offer only when `PUBLISHED`, `deadline >= today`, and either unrestricted or their university is allowed; otherwise `404`. Company sees only its own offers regardless of status; another company's offer → `404`. Admin → `404` (service returns `None`).

**Errors**

| HTTP | Code | When |
|---:|---|---|
| 401 | `unauthorized` | Missing/invalid access token for authenticated-access paths |
| 403 | `forbidden` | Declared permission is not actually evaluated; no normal 403 path observed (see §7) |
| 404 | `not_found` | `"Offer not found."` when unknown, not owned by the company, invisible/expired/unpublished for the student, or caller is admin |
| 429 | `rate_limited` | Throttle |
| 500 | `internal_error` | **Anonymous request currently fails with 500** because the service reads `request.user.role` before checking authentication (`AnonymousUser` has no `role`). Also possible if student profile missing on detail branch? The service catches `StudentProfile.DoesNotExist` and returns `None` → 404; only role/attribute errors cause 500 here. |

> OpenAPI documents `401`/`403` and response schema `InternshipOfferDetail` for this endpoint; real code has the anonymous 500 bug and returns `StudentOfferList` to students. See §7.

---

### 4.12 Offers — company

All endpoints here require active role `company`. Views obtain the profile with `CompanyProfile.objects.get(user=request.user)`; if a company user has **no `CompanyProfile`**, that raises `DoesNotExist` and the request returns `500 internal_error` (rather than creating a profile).

#### `POST /api/v1/offers`

* **Who can call:** company only (active). Same handler as `POST /api/v1/companies/me/offers`.
* **Path/query params:** none.
* **Request body (`application/json`)**: see the shared create/update fields below.

| Field | Type | Required | Constraints / notes |
|---|---|---:|---|
| `title` | string | yes | 1–200 chars, non-blank |
| `description` | string | yes | Non-blank text |
| `type` | string | yes | `STAGE` or `PFE` |
| `duration_months` | integer | yes | 1–12 |
| `wilaya` | string | yes | 1–100 chars |
| `is_remote` | boolean | no | Default `false` |
| `deadline` | date `YYYY-MM-DD` | yes | Any valid date at creation; publish checks `>= today` |
| `is_restricted` | boolean | no | Default `false` |
| `skill_ids` | array of UUID strings | no | Replaces offer skills; every ID must exist, else `400 validation_error` (`"Invalid skill IDs: ..."`, `details: {}`) and nothing is created (transaction rollback) |
| `university_ids` | array of UUID strings | no | When `is_restricted=true`, replaces allowed universities; invalid IDs → `400 validation_error` (`"Invalid university IDs: ..."`). When `is_restricted=false`, provided IDs cause allowed universities to be cleared. |

* `status` is **not writable** and is always forced to `DRAFT` on creation.
* Unknown extra JSON keys (including `status`, `company`) are ignored by the serializer.

**Success `201 Created`** — `InternshipOfferDetail`:

```json
{
  "id": "dddddddd-dddd-4ddd-8ddd-dddddddddddd",
  "title": "Backend Intern",
  "description": "Work on Django REST APIs.",
  "type": "STAGE",
  "duration_months": 6,
  "wilaya": "Alger",
  "is_remote": false,
  "deadline": "2026-12-31",
  "status": "DRAFT",
  "is_restricted": true,
  "company": {
    "id": "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
    "name": "Example Tech SARL",
    "wilaya": "Alger",
    "logo_url": "https://example.com/logo.png"
  },
  "skills": [
    { "id": "55555555-5555-4555-8555-555555555555", "name": "Python", "points": 80 }
  ],
  "allowed_universities": [
    {
      "id": "33333333-3333-4333-8333-333333333333",
      "name": "University of Algiers",
      "code": "UALGER",
      "wilaya": "Alger",
      "is_partner": true
    }
  ],
  "created_at": "2026-01-12T10:00:00Z",
  "updated_at": "2026-01-12T10:00:00Z"
}
```

**Errors**

| HTTP | Code | When |
|---:|---|---|
| 400 | `validation_error` | Missing/invalid field; invalid `skill_ids`/`university_ids` (`"Invalid skill IDs: ..."` / `"Invalid university IDs: ..."`, `details: {}`); transaction rolls back |
| 401 | `unauthorized` | Missing/invalid access token |
| 403 | `forbidden` | Non-company |
| 429 | `rate_limited` | Throttle |
| 500 | `internal_error` | Unexpected error, e.g. company user has no `CompanyProfile` |

---

#### `GET /api/v1/companies/me/offers`

* **Who can call:** company only (active).
* **Path params:** none.
* **Query params:**

| Param | Type | Required | Behaviour |
|---|---|---:|---|
| `status` | string | no | Exact filter `DRAFT`, `PUBLISHED`, or `CLOSED`; any other value returns an empty page (no 400) |
| `page` | integer | no | Page number |
| `page_size` | integer | no | Page size (max 100) |

* **Ordering:** newest first (`-created_at`).
* **Request body:** none.

**Success `200 OK`** — paginated envelope of `CompanyOfferList` (no `description`, `company`, or `updated_at`):

```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": "dddddddd-dddd-4ddd-8ddd-dddddddddddd",
      "title": "Backend Intern",
      "type": "STAGE",
      "duration_months": 6,
      "wilaya": "Alger",
      "is_remote": false,
      "deadline": "2026-12-31",
      "status": "DRAFT",
      "is_restricted": true,
      "skills": [
        { "id": "55555555-5555-4555-8555-555555555555", "name": "Python", "points": 80 }
      ],
      "allowed_universities": [
        {
          "id": "33333333-3333-4333-8333-333333333333",
          "name": "University of Algiers",
          "code": "UALGER",
          "wilaya": "Alger",
          "is_partner": true
        }
      ],
      "created_at": "2026-01-12T10:00:00Z"
    }
  ]
}
```

**Errors**

| HTTP | Code | When |
|---:|---|---|
| 401 | `unauthorized` | Missing/invalid token |
| 403 | `forbidden` | Non-company |
| 404 | `not_found` | Invalid/out-of-range `page` |
| 429 | `rate_limited` | Throttle |
| 500 | `internal_error` | Unexpected error, e.g. company user has no `CompanyProfile` |

---

#### `POST /api/v1/companies/me/offers`

* **Who can call:** company only (active). Same create handler/validation/response/errors as `POST /api/v1/offers`.
* **Path/query params:** none.
* **Request body, success `201`, and errors:** identical to `POST /api/v1/offers` above (always creates `DRAFT`, returns `InternshipOfferDetail`).

---

#### `GET /api/v1/companies/me/offers/{offer_id}`

* **Who can call:** company only (active), offer must belong to this company.
* **Path params:** `offer_id` (UUID, required).
* **Query params/body:** none.

**Success `200 OK`** — `InternshipOfferDetail` (same fields as the `POST /offers` 201 example; order of keys: id, title, description, type, duration_months, wilaya, is_remote, deadline, status, is_restricted, company, skills, allowed_universities, created_at, updated_at):

```json
{
  "id": "dddddddd-dddd-4ddd-8ddd-dddddddddddd",
  "title": "Backend Intern",
  "description": "Work on Django REST APIs.",
  "type": "STAGE",
  "duration_months": 6,
  "wilaya": "Alger",
  "is_remote": false,
  "deadline": "2026-12-31",
  "status": "PUBLISHED",
  "is_restricted": true,
  "company": {
    "id": "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
    "name": "Example Tech SARL",
    "wilaya": "Alger",
    "logo_url": "https://example.com/logo.png"
  },
  "skills": [
    { "id": "55555555-5555-4555-8555-555555555555", "name": "Python", "points": 80 }
  ],
  "allowed_universities": [
    {
      "id": "33333333-3333-4333-8333-333333333333",
      "name": "University of Algiers",
      "code": "UALGER",
      "wilaya": "Alger",
      "is_partner": true
    }
  ],
  "created_at": "2026-01-12T10:00:00Z",
  "updated_at": "2026-01-12T10:00:00Z"
}
```

**Errors:** `401 unauthorized`, `403 forbidden` (non-company), `404 not_found` (`"Offer not found."` when missing or owned by another company), `429 rate_limited`, `500 internal_error` (unexpected, e.g. no company profile).

---

#### `PATCH /api/v1/companies/me/offers/{offer_id}`

* **Who can call:** company only (active), owns the offer.
* **Path params:** `offer_id` (UUID, required).
* **Request body (`application/json`, partial — all optional):** same writable fields as create (`title`, `description`, `type`, `duration_months`, `wilaya`, `is_remote`, `deadline`, `is_restricted`, `skill_ids`, `university_ids`). `status`/`company` are not accepted; extra keys are ignored.
  * `skill_ids` replaces all offer skills (unknown IDs → `400 validation_error`, no changes).
  * `university_ids` replaces allowed universities when effective `is_restricted` is true (either already true and not changed, or set true in this request). If effective `is_restricted` is false and `university_ids` is supplied, allowed universities are cleared.
* Editing is allowed in `DRAFT` and `PUBLISHED`; editing a `CLOSED` offer → `409 invalid_transition`, `details: {"status": "Cannot edit a closed offer."}`.

**Success `200 OK`** — updated `InternshipOfferDetail`, e.g.:

```json
{
  "id": "dddddddd-dddd-4ddd-8ddd-dddddddddddd",
  "title": "Backend Intern (6 months)",
  "description": "Work on Django REST APIs and PostgreSQL.",
  "type": "STAGE",
  "duration_months": 6,
  "wilaya": "Alger",
  "is_remote": true,
  "deadline": "2027-01-15",
  "status": "DRAFT",
  "is_restricted": false,
  "company": {
    "id": "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
    "name": "Example Tech SARL",
    "wilaya": "Alger",
    "logo_url": "https://example.com/logo.png"
  },
  "skills": [
    { "id": "55555555-5555-4555-8555-555555555555", "name": "Python", "points": 80 },
    { "id": "77777777-7777-4777-8777-777777777777", "name": "PostgreSQL", "points": 60 }
  ],
  "allowed_universities": [],
  "created_at": "2026-01-12T10:00:00Z",
  "updated_at": "2026-01-13T08:30:00Z"
}
```

**Errors**

| HTTP | Code | When |
|---:|---|---|
| 400 | `validation_error` | Invalid field; invalid skill/university IDs (`"Invalid skill IDs: ..."` / `"Invalid university IDs: ..."`, `details: {}`) |
| 401 | `unauthorized` | Missing/invalid token |
| 403 | `forbidden` | Non-company |
| 404 | `not_found` | `"Offer not found."` (missing or not owned) |
| 409 | `invalid_transition` | Offer is `CLOSED`: message `"Invalid state transition."`, `details: {"status": "Cannot edit a closed offer."}` |
| 429 | `rate_limited` | Throttle |
| 500 | `internal_error` | Unexpected error (e.g. no company profile) |

---

#### `DELETE /api/v1/companies/me/offers/{offer_id}`

* **Who can call:** company only (active), owns the offer.
* **Path params:** `offer_id` (UUID, required).
* **Query params/body:** none.

**Success `204 No Content`** — empty body. Only `DRAFT` offers can be deleted.

**Errors**

| HTTP | Code | When |
|---:|---|---|
| 401 | `unauthorized` | Missing/invalid token |
| 403 | `forbidden` | Non-company |
| 404 | `not_found` | `"Offer not found."` (missing or not owned) |
| 409 | `invalid_transition` | Offer is not `DRAFT`: `details: {"status": "Only draft offers can be deleted."}` |
| 429 | `rate_limited` | Throttle |
| 500 | `internal_error` | Unexpected error (e.g. no company profile) |
| 409 | `resource_in_use` | Edge case only: `Application.offer` is `PROTECT`, so if a DRAFT offer somehow has application rows (not reachable via normal API flow), deletion raises `ProtectedError` and the handler maps it to `409 resource_in_use` with `details.protected_objects` |

---

#### `POST /api/v1/companies/me/offers/{offer_id}/publish`

* **Who can call:** company only (active), owns the offer.
* **Path params:** `offer_id` (UUID, required).
* **Query/body:** none required; the declared empty serializer accepts an empty body (`{}` / no body).
* **Transition:** `DRAFT → PUBLISHED` only.

**Publish requirements checked in this order (all missing items are collected):**
1. company profile `name` is non-blank (`"company name"`),
2. offer `title` non-blank (`"title"`),
3. offer `description` non-blank (`"description"`),
4. `deadline >= today` in Africa/Algiers local date (`"deadline must be today or later"`),
5. if `is_restricted=true`, at least one allowed university (`"at least one allowed university"`).

**Success `200 OK`** — `InternshipOfferDetail` with `"status": "PUBLISHED"`:

```json
{
  "id": "dddddddd-dddd-4ddd-8ddd-dddddddddddd",
  "title": "Backend Intern",
  "description": "Work on Django REST APIs.",
  "type": "STAGE",
  "duration_months": 6,
  "wilaya": "Alger",
  "is_remote": false,
  "deadline": "2026-12-31",
  "status": "PUBLISHED",
  "is_restricted": true,
  "company": {
    "id": "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
    "name": "Example Tech SARL",
    "wilaya": "Alger",
    "logo_url": "https://example.com/logo.png"
  },
  "skills": [
    { "id": "55555555-5555-4555-8555-555555555555", "name": "Python", "points": 80 }
  ],
  "allowed_universities": [
    {
      "id": "33333333-3333-4333-8333-333333333333",
      "name": "University of Algiers",
      "code": "UALGER",
      "wilaya": "Alger",
      "is_partner": true
    }
  ],
  "created_at": "2026-01-12T10:00:00Z",
  "updated_at": "2026-01-14T09:00:00Z"
}
```

**Errors**

| HTTP | Code | When |
|---:|---|---|
| 400 | `validation_error` | Only if a malformed body is rejected by DRF; the publish serializer itself has no fields |
| 401 | `unauthorized` | Missing/invalid token |
| 403 | `forbidden` | Non-company |
| 404 | `not_found` | `"Offer not found."` (missing or not owned) |
| 409 | `invalid_transition` | Offer is not `DRAFT`: `details: {"status": "Only draft offers can be published."}` |
| 422 | `business_rule_violation` | One or more publish requirements missing: message `"Offer cannot be published."`, `details: {"missing": ["company name", "..."]}` (only missing items included, in the order above) |
| 429 | `rate_limited` | Throttle |
| 500 | `internal_error` | Unexpected error (e.g. no company profile) |

---

#### `POST /api/v1/companies/me/offers/{offer_id}/close`

* **Who can call:** company only (active), owns the offer.
* **Path params:** `offer_id` (UUID, required).
* **Query/body:** none required (empty serializer).
* **Transition:** `PUBLISHED → CLOSED` only.

**Success `200 OK`** — `InternshipOfferDetail` with `"status": "CLOSED"`:

```json
{
  "id": "dddddddd-dddd-4ddd-8ddd-dddddddddddd",
  "title": "Backend Intern",
  "description": "Work on Django REST APIs.",
  "type": "STAGE",
  "duration_months": 6,
  "wilaya": "Alger",
  "is_remote": false,
  "deadline": "2026-12-31",
  "status": "CLOSED",
  "is_restricted": true,
  "company": {
    "id": "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
    "name": "Example Tech SARL",
    "wilaya": "Alger",
    "logo_url": "https://example.com/logo.png"
  },
  "skills": [
    { "id": "55555555-5555-4555-8555-555555555555", "name": "Python", "points": 80 }
  ],
  "allowed_universities": [
    {
      "id": "33333333-3333-4333-8333-333333333333",
      "name": "University of Algiers",
      "code": "UALGER",
      "wilaya": "Alger",
      "is_partner": true
    }
  ],
  "created_at": "2026-01-12T10:00:00Z",
  "updated_at": "2026-01-20T16:00:00Z"
}
```

**Errors**

| HTTP | Code | When |
|---:|---|---|
| 400 | `validation_error` | Only malformed body rejection by DRF; serializer has no fields |
| 401 | `unauthorized` | Missing/invalid token |
| 403 | `forbidden` | Non-company |
| 404 | `not_found` | `"Offer not found."` (missing or not owned) |
| 409 | `invalid_transition` | Offer is not `PUBLISHED`: `details: {"status": "Only published offers can be closed."}` |
| 429 | `rate_limited` | Throttle |
| 500 | `internal_error` | Unexpected error (e.g. no company profile) |

---

### 4.14 Applications

Statuses: `RECEIVED`, `IN_REVIEW`, `INTERVIEW`, `ACCEPTED`, `REJECTED`. Allowed transitions (one table in `apps/applications/models.py`):

| From | Allowed to |
|---|---|
| `RECEIVED` | `IN_REVIEW`, `REJECTED` |
| `IN_REVIEW` | `INTERVIEW`, `REJECTED` |
| `INTERVIEW` | `ACCEPTED`, `REJECTED` |
| `ACCEPTED` | — (final) |
| `REJECTED` | — (final) |

`ApplicationDetail.history` is ordered newest first (inherited `BaseModel.Meta.ordering = ["-created_at"]`). `changed_by` is the email of the acting user.

#### `POST /api/v1/offers/{offer_id}/apply`

* **Who can call:** active student only (`applications.permissions.IsStudent`). A student user with no `StudentProfile` gets `403 forbidden` (`"You do not have access to this resource."`) rather than an auto-created profile or a 404.
* **Path params:** `offer_id` (UUID, required).
* **Request body (`application/json`)**:

| Field | Type | Required | Constraints / notes |
|---|---|---:|---|
| `cover_letter` | string | no | Optional; default `""`. The serializer declares `max_length=3000`, **but the view reads `request.data.get("cover_letter", "")` directly and never runs that serializer**, so the 3000-character limit is not enforced by this endpoint (the DB column is `TextField`). |

* **Rules, evaluated strictly in this order:**
  1. Offer unknown or `status=DRAFT` → `Http404("Offer not found.")`; the custom handler maps it to `404 not_found` with the generic message `"The requested resource was not found."` (it ignores the custom message).
  2. Offer `status=CLOSED` or `deadline < today` (Africa/Algiers local date) → `400 offer_not_available`, message `"This offer is not available for applications."`.
  3. The student already has an application for this offer → `409 duplicate_application`, message `"An application for this offer already exists."`. (An `IntegrityError` race on the unique `(student, offer)` constraint is also converted to this error.)
  4. Offer `is_restricted=true` and the student has no university or the student's university is not in `allowed_universities` → `403 offer_restricted`, message `"This offer is restricted and cannot be accessed."`.
  5. Otherwise create `Application` with `status=RECEIVED`, compute and store `match_score` from current skills (or `null` if the offer has no skills), and create the initial history row (`from_status=""`, `to_status="RECEIVED"`, `changed_by=student.email`, `note="Application created."`) in one transaction.

**Success `201 Created`** — `ApplicationDetail`:

```json
{
  "id": "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee",
  "student": {
    "id": "11111111-1111-4111-8111-111111111111",
    "email": "student@example.com"
  },
  "offer": {
    "id": "dddddddd-dddd-4ddd-8ddd-dddddddddddd",
    "title": "Backend Intern"
  },
  "status": "RECEIVED",
  "match_score": "75.33",
  "cover_letter": "I am interested in this internship.",
  "created_at": "2026-01-16T10:00:00Z",
  "updated_at": "2026-01-16T10:00:00Z",
  "history": [
    {
      "id": "ffffffff-ffff-4fff-8fff-ffffffffffff",
      "from_status": "",
      "to_status": "RECEIVED",
      "changed_by": "student@example.com",
      "note": "Application created.",
      "created_at": "2026-01-16T10:00:00Z"
    }
  ]
}
```

**Errors**

| HTTP | Code | When |
|---:|---|---|
| 400 | `offer_not_available` | Offer is `CLOSED` or deadline is before today |
| 401 | `unauthorized` | Missing/invalid access token |
| 403 | `forbidden` | Caller is not a student, or student has no `StudentProfile` |
| 403 | `offer_restricted` | Restricted offer and student university missing/not allowed |
| 404 | `not_found` | Unknown offer or `DRAFT` offer (generic handler message) |
| 409 | `duplicate_application` | Already applied to this offer |
| 429 | `rate_limited` | Throttle |
| 500 | `internal_error` | Unexpected error |

> OpenAPI lists `offer_id` additionally as a required query parameter for this endpoint, which is a schema-generation artifact — in real routing `offer_id` is only a path parameter. See §7.

---

#### `GET /api/v1/applications/me`

* **Who can call:** active student only (`IsStudent`).
* **Path params:** none.
* **Query params:** `page`, `page_size` (default 20, max 100).
* **Ordering:** newest first (`-created_at`).
* **Request body:** none.

**Success `200 OK`** — paginated envelope of `ApplicationList` (compact objects: no `student`, `cover_letter`, `history`, or `updated_at`):

```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee",
      "status": "RECEIVED",
      "match_score": "75.33",
      "offer": {
        "id": "dddddddd-dddd-4ddd-8ddd-dddddddddddd",
        "title": "Backend Intern"
      },
      "created_at": "2026-01-16T10:00:00Z"
    }
  ]
}
```

**Errors**

| HTTP | Code | When |
|---:|---|---|
| 401 | `unauthorized` | Missing/invalid token |
| 403 | `forbidden` | Non-student |
| 404 | `not_found` | Invalid/out-of-range `page` |
| 429 | `rate_limited` | Throttle |
| 500 | `internal_error` | Unexpected error |

---

#### `GET /api/v1/applications/{application_id}`

* **Who can call:** any authenticated user **who is either the applying student or the company owning the related offer** (`IsAuthenticated` is the default; access is checked in `ApplicationService.can_access`). Any other authenticated user (another student, another company, an admin) gets `404`, not `403`.
* **Path params:** `application_id` (UUID, required).
* **Query params/body:** none.

**Success `200 OK`** — `ApplicationDetail`:

```json
{
  "id": "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee",
  "student": {
    "id": "11111111-1111-4111-8111-111111111111",
    "email": "student@example.com"
  },
  "offer": {
    "id": "dddddddd-dddd-4ddd-8ddd-dddddddddddd",
    "title": "Backend Intern"
  },
  "status": "IN_REVIEW",
  "match_score": "75.33",
  "cover_letter": "I am interested in this internship.",
  "created_at": "2026-01-16T10:00:00Z",
  "updated_at": "2026-01-17T09:30:00Z",
  "history": [
    {
      "id": "ffffffff-ffff-4fff-8fff-fffffffffff1",
      "from_status": "RECEIVED",
      "to_status": "IN_REVIEW",
      "changed_by": "company@example.com",
      "note": "Profile looks good.",
      "created_at": "2026-01-17T09:30:00Z"
    },
    {
      "id": "ffffffff-ffff-4fff-8fff-ffffffffffff",
      "from_status": "",
      "to_status": "RECEIVED",
      "changed_by": "student@example.com",
      "note": "Application created.",
      "created_at": "2026-01-16T10:00:00Z"
    }
  ]
}
```

**Errors**

| HTTP | Code | When |
|---:|---|---|
| 401 | `unauthorized` | Missing/invalid access token |
| 404 | `not_found` | `"Application not found."` when the application does not exist **or** the caller is not the owning student / owning company's user |
| 429 | `rate_limited` | Throttle |
| 500 | `internal_error` | Unexpected error |

---

#### `GET /api/v1/applications/{application_id}/candidate`

* **Who can call:** same access rule as `GET /applications/{application_id}` (owning student or company owning the offer); any other authenticated user / missing ID → `404 "Application not found."`.
* **Path params:** `application_id` (UUID, required).
* **Query params/body:** none.
* **Data source:** database only. Skills, profile, CV, and the **cached** GitHub snapshot are read; GitHub is never called. `profile` is `null` if the candidate has no `StudentProfile`; in that case `skills` is `[]`, every `cv` array is `[]`, and `github` is `null`. If a profile exists, `skills` comes from `StudentSkill` (ordered by skill name via model ordering), CV arrays use model default ordering (educations/experiences `-start_date`, projects `-created_at`, languages `name`), and `github` is `null` unless a `GithubSnapshot` exists.

**Success `200 OK`** — candidate payload (same shape as §2.11):

```json
{
  "student": {
    "id": "11111111-1111-4111-8111-111111111111",
    "email": "student@example.com"
  },
  "profile": {
    "first_name": "Amina",
    "last_name": "Benali",
    "university": {
      "id": "33333333-3333-4333-8333-333333333333",
      "name": "University of Algiers",
      "code": "UALGER"
    }
  },
  "skills": [
    { "id": "55555555-5555-4555-8555-555555555555", "name": "Python", "points": 80 }
  ],
  "cv": {
    "educations": [
      {
        "id": "88888888-8888-4888-8888-888888888888",
        "institution": "USTHB",
        "degree": "Licence",
        "field": "Computer Science",
        "start_date": "2022-09-01",
        "end_date": "2025-06-30"
      }
    ],
    "experiences": [
      {
        "id": "99999999-9999-4999-8999-999999999999",
        "title": "Backend Intern",
        "organization": "Example Co",
        "start_date": "2024-06-01",
        "end_date": "2024-08-31",
        "description": "Built REST APIs with Django."
      }
    ],
    "projects": [
      {
        "id": "aaaaaaaa-1111-4111-8111-aaaaaaaaaaaa",
        "title": "Internship Portal",
        "description": "A Django REST API for internship applications.",
        "url": "https://example.com/projects/portal"
      }
    ],
    "languages": [
      {
        "id": "bbbbbbbb-1111-4111-8111-bbbbbbbbbbbb",
        "name": "Arabic",
        "level": "NATIVE"
      }
    ]
  },
  "github": {
    "username": "octocat",
    "repos": [
      {
        "name": "alpha",
        "description": "Example repository",
        "url": "https://github.com/octocat/alpha",
        "language": "Python",
        "stars": 12,
        "updated_at": "2026-01-10T00:00:00Z"
      }
    ],
    "top_languages": [
      { "language": "Python", "count": 2 }
    ],
    "fetched_at": "2026-01-15T10:00:00Z"
  }
}
```

**Errors**

| HTTP | Code | When |
|---:|---|---|
| 401 | `unauthorized` | Missing/invalid token |
| 404 | `not_found` | `"Application not found."` (missing application, or caller is not the owning student/company) |
| 429 | `rate_limited` | Throttle |
| 500 | `internal_error` | Unexpected error |

> OpenAPI documents only a generic `{"description": "Candidate data"}` 200 response (no schema) for this endpoint. See §7.

---

#### `PATCH /api/v1/applications/{application_id}/status`

* **Who can call:** any authenticated user who is the owning student or the company owning the related offer. Access differences from GET detail: nonexistent application → `404 "Application not found."`; existing application the caller cannot access (including admin, other student, other company) → `403 forbidden` with `"You do not have access to this resource."`.
* **Path params:** `application_id` (UUID, required).
* **Request body (`application/json`)**:

| Field | Type | Required | Constraints / notes |
|---|---|---:|---|
| `status` | string | yes | Any non-empty string at serializer level; service checks it is one of the five status values and that the transition is allowed, otherwise `409 invalid_transition` |
| `note` | string | no | Optional; blank allowed; default `""`; stored on the new history row |

* **Behaviour:** locks the application row (`SELECT ... FOR UPDATE`), verifies transition, updates `status`, and inserts an `ApplicationStatusHistory` row (`from_status`, `to_status`, `changed_by=request.user`, `note`) in one transaction. `match_score` is never changed here.

**Success `200 OK`** — updated `ApplicationDetail` including the new history row (newest first):

```json
{
  "id": "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee",
  "student": {
    "id": "11111111-1111-4111-8111-111111111111",
    "email": "student@example.com"
  },
  "offer": {
    "id": "dddddddd-dddd-4ddd-8ddd-dddddddddddd",
    "title": "Backend Intern"
  },
  "status": "INTERVIEW",
  "match_score": "75.33",
  "cover_letter": "I am interested in this internship.",
  "created_at": "2026-01-16T10:00:00Z",
  "updated_at": "2026-01-18T11:00:00Z",
  "history": [
    {
      "id": "ffffffff-ffff-4fff-8fff-fffffffffff2",
      "from_status": "IN_REVIEW",
      "to_status": "INTERVIEW",
      "changed_by": "company@example.com",
      "note": "Interview scheduled for Monday.",
      "created_at": "2026-01-18T11:00:00Z"
    },
    {
      "id": "ffffffff-ffff-4fff-8fff-fffffffffff1",
      "from_status": "RECEIVED",
      "to_status": "IN_REVIEW",
      "changed_by": "company@example.com",
      "note": "Profile looks good.",
      "created_at": "2026-01-17T09:30:00Z"
    },
    {
      "id": "ffffffff-ffff-4fff-8fff-ffffffffffff",
      "from_status": "",
      "to_status": "RECEIVED",
      "changed_by": "student@example.com",
      "note": "Application created.",
      "created_at": "2026-01-16T10:00:00Z"
    }
  ]
}
```

**Errors**

| HTTP | Code | When |
|---:|---|---|
| 400 | `validation_error` | Missing `status` field, blank status, or non-string/blank `note` shape rejected by DRF |
| 401 | `unauthorized` | Missing/invalid access token |
| 403 | `forbidden` | Application exists but caller is not its student or the owning company (message `"You do not have access to this resource."`) |
| 404 | `not_found` | `"Application not found."` (application does not exist) |
| 409 | `invalid_transition` | Unknown status value or transition not allowed from current status; message `"Invalid state transition."`, `details: {}` |
| 429 | `rate_limited` | Throttle |
| 500 | `internal_error` | Unexpected error |

> OpenAPI additionally lists `application_id` as a required **query** parameter on this operation; it is only a path parameter in real routing. See §7.

---

#### `GET /api/v1/companies/me/offers/{offer_id}/applications`

* **Who can call:** company only (active), offer must belong to this company.
* **Path params:** `offer_id` (UUID, required).
* **Query params:**

| Param | Type | Required | Behaviour |
|---|---|---:|---|
| `status` | string | no | Exact filter (`RECEIVED`, `IN_REVIEW`, `INTERVIEW`, `ACCEPTED`, `REJECTED`); any other value returns an empty page (no 400) |
| `page` | integer | no | Page number |
| `page_size` | integer | no | Page size (max 100) |

* **Ordering:** `match_score` descending with `null`s last (`order_by(F("match_score").desc(nulls_last=True))`). Ties have no explicit secondary ordering.
* **Request body:** none.

**Success `200 OK`** — paginated envelope of `ApplicationList`:

```json
{
  "count": 2,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee",
      "status": "RECEIVED",
      "match_score": "75.33",
      "offer": {
        "id": "dddddddd-dddd-4ddd-8ddd-dddddddddddd",
        "title": "Backend Intern"
      },
      "created_at": "2026-01-16T10:00:00Z"
    },
    {
      "id": "eeeeeeee-1111-4111-8111-eeeeeeeeeeee",
      "status": "IN_REVIEW",
      "match_score": null,
      "offer": {
        "id": "dddddddd-dddd-4ddd-8ddd-dddddddddddd",
        "title": "Backend Intern"
      },
      "created_at": "2026-01-15T12:00:00Z"
    }
  ]
}
```

**Errors**

| HTTP | Code | When |
|---:|---|---|
| 401 | `unauthorized` | Missing/invalid token |
| 403 | `forbidden` | Non-company |
| 404 | `not_found` | `"Offer not found."` when offer does not exist or is not owned by this company; or invalid/out-of-range `page` |
| 429 | `rate_limited` | Throttle |
| 500 | `internal_error` | Unexpected error, including a company user with no `CompanyProfile` (`_get_company` uses `.get`) |

> OpenAPI additionally lists `offer_id` as a required **query** parameter for this operation, and documents the response as a plain array. Real code paginates it. See §7.

---

## 5. Screen-oriented flows by role

These are frontend call orders derived from the implemented permissions and data dependencies. They only reference endpoints documented above.

### 5.1 Student screens

| # | Screen / trigger | Frontend action | Endpoint(s) in order | Notes |
|---:|---|---|---|---|
| 1 | Splash / session restore | Read stored tokens; validate access token; refresh if needed | `GET /api/v1/auth/me`; on 401 `POST /api/v1/auth/refresh`; retry `GET /api/v1/auth/me` | Refresh returns a new refresh token because rotation is on; replace both stored tokens. |
| 2 | Register (student) | Submit email/password/confirm | `POST /api/v1/auth/register/student` | 201 returns tokens + user; role is forced `student`. |
| 3 | Login | Submit email/password | `POST /api/v1/auth/login` | Handle `401 invalid_credentials` and `403 account_disabled`. |
| 4 | Profile screen | Load profile, load reference lists, save profile | `GET /api/v1/students/me` → `GET /api/v1/universities?search=` / `GET /api/v1/specialties?search=` (as needed) → `PATCH /api/v1/students/me` | First GET/PATCH auto-creates an empty profile. Do not expect a `skills` key in the profile response. |
| 5 | Skills screen | Search catalog skills, save selection | `GET /api/v1/skills?search=` → `PUT /api/v1/students/me/skills` with `{"skill_ids": [...]}` → `GET /api/v1/students/me/skills` (to re-render) | GET/PUT return a plain array of `Skill`, not an object. |
| 6 | CV — Education | List / add / edit / delete | `GET /api/v1/students/me/cv/educations`; `POST /api/v1/students/me/cv/educations`; `PATCH` or `DELETE /api/v1/students/me/cv/educations/{education_id}` | Lists are plain arrays. Enforce `end_date >= start_date` client-side too. |
| 7 | CV — Experience | List / add / edit / delete | `GET /api/v1/students/me/cv/experiences`; `POST /api/v1/students/me/cv/experiences`; `PATCH` or `DELETE /api/v1/students/me/cv/experiences/{experience_id}` | Same date-order rule. |
| 8 | CV — Projects | List / add / edit / delete | `GET /api/v1/students/me/cv/projects`; `POST /api/v1/students/me/cv/projects`; `PATCH` or `DELETE /api/v1/students/me/cv/projects/{project_id}` | `description` required. |
| 9 | CV — Languages | List / add / edit / delete | `GET /api/v1/students/me/cv/languages`; `POST /api/v1/students/me/cv/languages`; `PATCH` or `DELETE /api/v1/students/me/cv/languages/{language_id}` | Duplicate name for same student → `409 duplicate_entry`. |
| 10 | GitHub screen | Load cache; set/clear username; refresh | `GET /api/v1/students/me/github` → `PUT /api/v1/students/me/github` with `{"username": "..."}` (or `""` to clear) → `POST /api/v1/students/me/github/refresh` → re-render returned payload | PUT never calls GitHub. Refresh returns `stale: true` fallback when GitHub fails and a snapshot exists. |
| 11 | Offers list | Load offers with filters/search | `GET /api/v1/offers?type=&wilaya=&is_remote=&search=&skills=&page=&page_size=` | Paginated; only visible published/non-expired offers; includes `match_score`. |
| 12 | Offer detail | Open an offer | `GET /api/v1/offers/{offer_id}` | Student response has `match_score`, no `allowed_universities`. |
| 13 | Apply modal | Submit cover letter | `POST /api/v1/offers/{offer_id}/apply` with optional `{"cover_letter": "..."}` | Do not rely on the API enforcing 3000 chars (see §7). Handle `400 offer_not_available`, `403 offer_restricted`, `409 duplicate_application`. |
| 14 | My applications | List and open application | `GET /api/v1/applications/me` → `GET /api/v1/applications/{application_id}` | Paginated list of compact items; detail includes status history. |
| 15 | Application candidate (if shown) | View own candidate snapshot | `GET /api/v1/applications/{application_id}/candidate` | Same access as detail; reads cached GitHub data only. |
| 16 | Logout | Blacklist refresh token | `POST /api/v1/auth/logout` with `{"refresh": "<refresh>"}` | Requires valid access token; 204. Discard local tokens. |

### 5.2 Company screens

| # | Screen / trigger | Frontend action | Endpoint(s) in order | Notes |
|---:|---|---|---|---|
| 1 | Session restore / register / login | Same auth pattern as student | `GET /api/v1/auth/me`; `POST /api/v1/auth/refresh`; `POST /api/v1/auth/register/company`; `POST /api/v1/auth/login` | Company role forced at registration. |
| 2 | Company profile | Load, edit, save | `GET /api/v1/companies/me` → `PATCH /api/v1/companies/me` | First GET/PATCH auto-creates profile. Set `name` before publishing offers: publish rejects blank company name. |
| 3 | Offer editor — references | Load skills and universities for selection | `GET /api/v1/skills?search=&page=&page_size=`; `GET /api/v1/universities?search=&page=&page_size=` | Use returned IDs for `skill_ids` / `university_ids`. |
| 4 | Offer editor — create draft | Submit offer form | `POST /api/v1/offers` **or** `POST /api/v1/companies/me/offers` | Always created as `DRAFT`, 201 `InternshipOfferDetail`. Invalid skill/university IDs → `400 validation_error`. |
| 5 | My offers list | Load company offers (optionally filter status) | `GET /api/v1/companies/me/offers?status=&page=&page_size=` | Paginated `CompanyOfferList`; newest first. |
| 6 | Offer detail / edit | Open offer, save edits, or delete draft | `GET /api/v1/companies/me/offers/{offer_id}` → `PATCH /api/v1/companies/me/offers/{offer_id}`; if draft `DELETE /api/v1/companies/me/offers/{offer_id}` | PATCH allowed on `DRAFT`/`PUBLISHED`, rejected with `409 invalid_transition` on `CLOSED`. DELETE only `DRAFT`. |
| 7 | Publish action | Publish a draft | `POST /api/v1/companies/me/offers/{offer_id}/publish` | Empty body. Handle `409 invalid_transition` (not draft) and `422 business_rule_violation` with `details.missing`. |
| 8 | Applicants list | Load applicants for an offer, filter by status | `GET /api/v1/companies/me/offers/{offer_id}/applications?status=&page=&page_size=` | Paginated `ApplicationList` ordered by `match_score` desc nulls last. Only own offers (otherwise 404). |
| 9 | Applicant detail | Open application detail and candidate snapshot | `GET /api/v1/applications/{application_id}` → `GET /api/v1/applications/{application_id}/candidate` | Candidate includes profile, skills, CV, cached GitHub. |
| 10 | Applicant status action | Transition status with optional note | `PATCH /api/v1/applications/{application_id}/status` with `{"status": "...", "note": "..."}` | Follow allowed transition table; unknown/disallowed → `409 invalid_transition`. |
| 11 | Close offer | Stop accepting applications | `POST /api/v1/companies/me/offers/{offer_id}/close` | Only `PUBLISHED → CLOSED`; empty body. |
| 12 | Logout | Blacklist refresh token | `POST /api/v1/auth/logout` | 204; discard local tokens. |

### 5.3 Admin screens

Admin accounts cannot self-register through the API; they are created outside it (Django admin/management). Admin calls still use the same JWT login.

| # | Screen / trigger | Frontend action | Endpoint(s) in order | Notes |
|---:|---|---|---|---|
| 1 | Login | Submit email/password | `POST /api/v1/auth/login` → `GET /api/v1/auth/me` | Verify `role == "admin"` before showing admin UI. |
| 2 | Catalog overview | Load catalog lists | `GET /api/v1/universities`; `GET /api/v1/specialties`; `GET /api/v1/skills` (with `search`, `wilaya`/`domain`/`category`, `page`, `page_size` as needed) | Any authenticated active user can read; admin-only writes are below. |
| 3 | Skills management — create | Create a skill | `POST /api/v1/skills` with `{"name","category","points"}` | **Currently returns `405 method_not_allowed` for admin because `SkillListView` shadows `SkillCreateView` (verified; see §7).** Intended response is 201 `Skill`, duplicate may be `400 validation_error` or `409 duplicate_entry`. Workaround until fixed: upload skills via `POST /api/v1/catalog/import` (`type=skills`), which also upserts existing skills by slug. |
| 4 | Skills management — view/edit | Open skill, update fields | `GET /api/v1/skills/{skill_id}` → `PATCH /api/v1/skills/{skill_id}` | Partial update; changing `name` regenerates `slug`. |
| 5 | Skills management — delete | Delete unused skill | `DELETE /api/v1/skills/{skill_id}` | 204; if referenced by any `StudentSkill`/`OfferSkill` → `409 resource_in_use`. |
| 6 | Catalog import | Upload CSV/JSON file | `POST /api/v1/catalog/import` (`multipart/form-data`: `type`, `file`) | 200 `{"created","updated","total"}`; all-or-nothing; oversized/wrong type → `400 validation_error` (not 413). |
| 7 | Logout | Blacklist refresh token | `POST /api/v1/auth/logout` | 204. |

---

## 6. Verification: endpoint counts and API.md ↔ OpenAPI ↔ URLs

Counts below are over the `/api/v1` API only (Django admin `/admin/`, `/schema/`, `/docs/` are outside the API and excluded).

| Source | What is counted | Count |
|---|---|---:|
| `docs/API.md` §3 endpoint index / §4 endpoint headings | HTTP operations (`METHOD path`) | **60** |
| `docs/API.md` §3 endpoint index | Unique path templates | **37** |
| `docs/openapi.yml` (`paths`) | Path items | **37** |
| `docs/openapi.yml` (`paths.*.<method>`) | Operations | **60** |
| `docs/openapi.yml` (`components.schemas`) | Schemas | **53** |
| URL configuration (API routes only) | URL patterns (`urlpatterns` entries) | **38** |
| URL configuration (API routes only) | Operations declared by view handlers across all patterns | **60** |
| URL configuration (effective routing) | Operations actually reachable | **59** |

**Conclusion:** the declared contracts agree on **60 operations**, but the running URL resolver only reaches **59** of them.

* `docs/openapi.yml` has **37 path items / 60 operations** and `docs/API.md` lists the same **37 unique paths / 60 declared operations**.
* The URL configuration has **38 `urlpatterns` entries** (one extra vs the 37 path items) and declares **60 view-handler operations**.
* The extra pattern is the **duplicate `/api/v1/skills` registration** in `apps/catalog/urls.py`:
  * first `path("skills", SkillListView.as_view(), name="skill-list")` — only implements `get`;
  * second `path("skills", SkillCreateView.as_view(), name="skill-create")` — only implements `post`.
* Django resolves URLs **first-match**, so `resolve("/api/v1/skills")` always returns `skill-list` / `SkillListView`. The second pattern (`skill-create`) is **unreachable**; `POST /api/v1/skills` by an authenticated admin returns **`405 method_not_allowed`** (verified). Non-admin/anonymous callers hit `SkillListView`'s permission first (`403`/`401`).
* Net effect: OpenAPI's `POST /api/v1/skills` operation (201 in the schema) is a **real mismatch** — it exists in `docs/openapi.yml` and in the `SkillCreateView` class, but not in effective routing. All other 59 operations are reachable and match the path/method pairs across API.md, OpenAPI, and URLconf.

**Schema/documentation mismatches found when comparing the three sources** (details and real behaviour in §7):

| # | Area | API.md (written from code) | `docs/openapi.yml` | URLs/views |
|---:|---|---|---|---|
| 1 | `POST /api/v1/skills` routing | Documented as declared endpoint, flagged **unreachable → 405 for admin** | Documents 201 operation | Duplicate `skills` URL pattern; first `SkillListView` shadows `SkillCreateView` |
| 2 | Student profile `skills` field | Omitted from actual response | `StudentProfile` declares `skills` (required) | Model relation is `student_profile.skills`; serializer source is `student_skills.skill` |
| 3 | `GET`/`PUT /students/me/skills` response | Plain array of `Skill` | `StudentSkillList` object | `StudentSkillsView` serializes `SkillSerializer(..., many=True)` |
| 4 | Catalog list query params (`search`, `wilaya`, `domain`, `category`, pagination) | Implemented and documented | Missing from OpenAPI operation parameters | Implemented in views/repositories |
| 5 | Pagination on catalog lists, `/offers`, `/companies/me/offers`, `/applications/me`, `/companies/me/offers/{id}/applications` | `{count,next,previous,results}` envelope | Plain `array` response | `StandardPagination` used in views |
| 6 | `POST /catalog/import` oversized file | `400 validation_error` under `file` | Includes `413` | Serializer `validate_file` raises 400 |
| 7 | Refresh/logout with invalid/expired/blacklisted refresh token | `401 invalid_credentials` (`400` only for missing/malformed body field) | Documents `400` for invalid token case | Services raise `InvalidCredentials` (401) |
| 8 | Duplicate skill on `PATCH /skills/{skill_id}` (and declared `POST`) | Can be `400 validation_error` (serializer) or `409 duplicate_entry` (service) | Only documents serializer-side 400 pattern | Both checks exist |
| 9 | `POST /offers/{offer_id}/apply` | `cover_letter` max 3000 is declared in serializer but **not enforced**; DRAFT/unknown → generic 404 message; no student profile → `403 forbidden` | `ApplicationCreateRequest` has `maxLength: 3000`; no 403-for-no-profile distinction | View reads raw `request.data` |
| 10 | Anonymous `GET /offers/{offer_id}` | Verified `500 internal_error` | Documents `401`/`403` | Service accesses `AnonymousUser.role`; declared permission is object-level only |
| 11 | Extra required query params in OpenAPI | Not real request params | `offer_id` on `POST /offers/{offer_id}/apply` and `GET /companies/me/offers/{offer_id}/applications`; `application_id` on `PATCH /applications/{application_id}/status` | IDs are only path parameters in URLconf |
| 12 | Shared offer detail student branch | `StudentOfferList` (has `match_score`, no `allowed_universities`) | Response schema is only `InternshipOfferDetail` | View chooses serializer by `request.user.role` |
| 13 | Candidate endpoint 200 response | Full JSON object (profile/skills/CV/github) | Generic `{"description": "Candidate data"}` with no schema | View returns plain dict |
| 14 | Missing profiles on offer/company endpoints | `500 internal_error` (`StudentProfile.objects.get` / `CompanyProfile.objects.get`) | Not documented | Views use `.get(user=...)` |

---

## 7. Discrepancies, quirks, and unclear behaviour

This section records real behaviour that differs from `docs/openapi.yml`, from what a frontend would assume, or that is inconsistent across endpoints. Nothing here was changed (task is documentation only); each item names the code path so it can be fixed or confirmed separately.

### 7.1 OpenAPI / documentation mismatches (verified against real code)

1. **`StudentProfile.skills` is missing from real responses.**
   * `StudentProfileSerializer` declares `skills = SkillSerializer(source="student_skills.skill", many=True, read_only=True)`, but `StudentSkill.student` has `related_name="skills"` (so the relation is `skills`, not `student_skills`); DRF silently omits the field when the source attribute cannot be resolved.
   * Actual `GET/PATCH /api/v1/students/me` JSON has **no `skills` key** (verified by serializing a real `StudentProfile`).
   * `docs/openapi.yml` `StudentProfile` schema includes `skills` and marks it required.
   * Frontend should call `GET /api/v1/students/me/skills` instead.

2. **`GET/PUT /api/v1/students/me/skills` response shape.**
   * Real responses are a **plain JSON array of `Skill` objects** (`id`, `name`, `slug`, `category`, `points`, `created_at`, `updated_at`).
   * OpenAPI documents `StudentSkillList` (object with `skill_ids`) for both operations. The PUT **request** really is `{"skill_ids": [...]}`; only the response schema is wrong.

3. **Catalog list query parameters are absent from OpenAPI.**
   * `GET /api/v1/universities` supports `search` (name/code) and `wilaya`.
   * `GET /api/v1/specialties` supports `search` (name/code) and `domain`.
   * `GET /api/v1/skills` supports `search` (name/category) and `category`.
   * All three support `page` and `page_size` through `StandardPagination`.
   * `docs/openapi.yml` has no query parameters for these list operations (and documents an array response; see next item).

4. **Pagination envelope is not represented for several endpoints.**
   * Real response for `GET /api/v1/universities`, `/specialties`, `/skills`, `/offers`, `/companies/me/offers`, `/applications/me`, and `/companies/me/offers/{offer_id}/applications` is `{"count": ..., "next": ..., "previous": ..., "results": [...]}`.
   * OpenAPI documents `type: array` for these 200 responses. There are no shared paginated-wrapper schemas in `docs/openapi.yml`.

5. **`POST /api/v1/catalog/import` oversized file status.**
   * OpenAPI includes `413`. The serializer checks the 1 MB limit and raises a DRF validation error, which the handler returns as **`400 validation_error`** with details under `file`.

6. **Refresh/logout invalid-token status.**
   * Real code returns **`401 invalid_credentials`** with `"Invalid or expired refresh token."` for an invalid, expired, blacklisted refresh token, or (refresh) an inactive/missing user.
   * `400 validation_error` occurs only when the `refresh` field is missing/blank/malformed at the serializer level.
   * OpenAPI describes `400` for the invalid/expired token case (and does not make the 401 distinction clear).

7. **Duplicate skill status is not single-valued.**
   * `SkillCreateSerializer.validate_name` / `SkillUpdateSerializer.validate_name` catch a slug that already exists and raise `400 validation_error` (details under `name`).
   * `SkillService.create` / `update` also check duplicates and raise `409 duplicate_entry` (details under `name`/`slug`).
   * Normal duplicate requests are usually rejected by the serializer first (400); the 409 path is reachable when the service check is the first to detect a conflict (for example a concurrent create or a duplicate not caught by the slug pre-check). OpenAPI lists both 400 and 409 responses for skill create/update, but the same duplicate input can surface under either status depending on which check catches it. (For `POST /skills`, the routing bug in item 14 currently blocks the request before validation.)

8. **`POST /api/v1/offers/{offer_id}/apply` validation differs from schema.**
   * OpenAPI request schema (`ApplicationCreateRequest`) limits `cover_letter` to 3000 characters, but the view uses raw `request.data.get("cover_letter", "")` and **never runs `ApplicationCreateSerializer`**, so the 3000 limit is not enforced by the API (DB column is `TextField`).
   * A student user with no `StudentProfile` returns `403 forbidden` (`"You do not have access to this resource."`).
   * Unknown/DRAFT offer raises `Http404("Offer not found.")`, but the global exception handler replaces the message with the generic `"The requested resource was not found."`.

9. **Anonymous `GET /api/v1/offers/{offer_id}` returns 500, not 401/403.**
   * Verified request: anonymous `GET /api/v1/offers/11111111-1111-1111-1111-111111111111` → `500` with `{"error":{"code":"internal_error","message":"An internal server error occurred.","details":{}}}`.
   * Cause: `OfferDetailView.permission_classes = [IsStudentOrCompanyOwner]`, but that class only implements `has_object_permission`; the view never calls `check_object_permissions` and `InternshipOfferService.get_offer_detail` executes `user.role` on `AnonymousUser`, raising `AttributeError`. OpenAPI lists `401`/`403` for this endpoint.

10. **Extra required query parameters in OpenAPI.**
    * `POST /api/v1/offers/{offer_id}/apply` documents required query param `offer_id`.
    * `PATCH /api/v1/applications/{application_id}/status` documents required query param `application_id`.
    * `GET /api/v1/companies/me/offers/{offer_id}/applications` documents required query param `offer_id`.
    * In real routing these IDs are **path parameters only**; sending/omitting a query duplicate is unnecessary. (Generated `extend_schema` `OpenApiParameter` entries did not specify `location="path"`.)

11. **Shared offer detail response schema is incomplete for students.**
    * OpenAPI documents only `InternshipOfferDetail` for `GET /api/v1/offers/{offer_id}`.
    * Real student response is `StudentOfferList`: includes `match_score`, excludes `allowed_universities` (and `updated_at`). Company response uses `InternshipOfferDetail` and includes `allowed_universities`.

12. **Candidate endpoint has no response schema in OpenAPI.**
    * OpenAPI only says `200: {"description": "Candidate data"}`. The real payload structure is in §2.11.

13. **GitHub PUT documentation is thinner than real behaviour.**
    * OpenAPI documents the `username` request and a 400 validation error, but clearing `username=""` deletes the snapshot and resets `github_synced_at` (returns cached empty payload), changing username deletes the snapshot, and submitting the same username returns the existing cached snapshot; none of this is described in the schema. Also `GET` never calls GitHub by design.

14. **`POST /api/v1/skills` is shadowed by a duplicate URL pattern and returns 405 for admin (verified).**
    * `apps/catalog/urls.py` registers `path("skills", SkillListView.as_view(), name="skill-list")` before `path("skills", SkillCreateView.as_view(), name="skill-create")`. Both resolve to the same path string.
    * Django's resolver returns the **first** match: `resolve("/api/v1/skills").url_name == "skill-list"` (verified). `SkillListView` implements only `get`, so an authenticated admin `POST /api/v1/skills` returns `405 method_not_allowed` (verified real response: `{"error":{"code":"method_not_allowed","message":"Méthode «POST» non autorisée.","details":{}}}`, message localized to French). Anonymous gets `401` and non-admin `403` from `SkillListView`'s permission before method dispatch.
    * OpenAPI lists `POST /api/v1/skills` as a working 201 operation (`SkillCreateView` exists but is unreachable). Effective reachable API operations: **59 of 60**.
    * Workaround without code changes: create/upsert skills via `POST /api/v1/catalog/import` with `type=skills` (upsert by normalized slug). Updates via `PATCH /api/v1/skills/{skill_id}` work because that route is distinct.

### 7.2 Real implementation quirks / risks (not only doc mismatches)

15. **Missing profiles can cause 500 on offer/company endpoints.**
    * `GET /api/v1/offers` uses `StudentProfile.objects.get(user=request.user)`; a student without a profile → `500 internal_error` (other student endpoints auto-create a profile, this one does not).
    * `POST /api/v1/offers`, `GET/POST /api/v1/companies/me/offers`, `GET/PATCH/DELETE /api/v1/companies/me/offers/{offer_id}`, publish, close, and `GET /api/v1/companies/me/offers/{offer_id}/applications` use `CompanyProfile.objects.get(user=request.user)`; a company user without a profile → `500 internal_error`.
    * In contrast, `GET/PATCH /api/v1/companies/me`, `GET/PATCH /api/v1/students/me`, and all CV endpoints auto-create the profile.
    * `GET /api/v1/offers/{offer_id}` catches missing company/student profile and returns `404` instead.
    * Frontend workaround: ensure the student/company calls their profile GET once before using offer/company list/apply endpoints.

16. **`Application.offer` uses `PROTECT` while `DELETE offer` is allowed for DRAFT.**
    * Normal API flow never creates an application against a DRAFT offer, but if such rows exist in the database (admin/fixtures), `DELETE /companies/me/offers/{offer_id}` would hit `ProtectedError`; the global handler maps it to `409 resource_in_use` with `details.protected_objects`. This is not a normal frontend state.

17. **Access-control inconsistencies across application endpoints.**
    * `GET /applications/{id}` and `GET /applications/{id}/candidate`: inaccessible or missing → `404 "Application not found."`.
    * `PATCH /applications/{id}/status`: missing → `404 "Application not found."`; existing but inaccessible → `403 forbidden` (`"You do not have access to this resource."`). An admin is treated as not having access (no admin override).
    * `ApplyOfferView`: student without profile → `403 forbidden` (not 404/409).
    * `GET /companies/me/offers/{offer_id}/applications`: non-owned/missing offer → `404 "Offer not found."`.

18. **Pagination is inconsistent across endpoints.**
    * Paginated: catalog lists, student offers, company offers, `/applications/me`, company-offer applications.
    * Plain arrays: `/students/me/skills` (and PUT), all CV lists (`educations`, `experiences`, `projects`, `languages`).
    * CV detail endpoints are plain objects and not paginated.

19. **Some filter values are not validated and silently produce empty results.**
    * `GET /offers?type=INVALID` → empty list (no 400).
    * `GET /companies/me/offers?status=INVALID` → empty list.
    * `GET /companies/me/offers/{id}/applications?status=INVALID` → empty list.
    * `GET /offers?is_remote=anything` → treated as `false` unless the lowercased value is exactly `"true"`.
    * `GET /offers` `skills` is comma-split; the code does not validate each token as a UUID or reject malformed tokens at the view level. Treat it as a backend robustness caveat; always send valid skill UUIDs.

20. **`GET /applications/{id}/candidate` GitHub data never refreshes.**
    * It reads `GithubSnapshot` from the database via `GitHubService.get_candidate_github`; no GitHub API call and no TTL check. If a candidate's snapshot is stale or absent, the payload reflects that (`github: null` when absent). Companies must rely on the student having refreshed it.

21. **GitHub refresh cache semantics worth knowing for UI.**
    * Cache TTL is 300 seconds by default (`GITHUB_CACHE_TTL_SECONDS`), checked against `snapshot.fetched_at`.
    * `304 Not Modified` updates `fetched_at` but leaves `profile.github_synced_at` and snapshot content unchanged; UI that displays `synced_at` should not expect it to move on every refresh.
    * Rate-limit/unavailability fallback returns `200` with the old snapshot and `stale: true`, not an error.
    * A GitHub `404` (user not found) returns `404` and is **not** treated as a fallback case, even if a snapshot exists (the old snapshot is not returned for 404).

22. **Offer update when un-restricting without `university_ids`.**
    * `PATCH /companies/me/offers/{id}` with `{"is_restricted": false}` (and no `university_ids`) leaves any existing `OfferAllowedUniversity` rows in the database; they simply have no effect while `is_restricted=false`. If `university_ids` is included with effective `is_restricted=false`, the rows are cleared. Re-restricting later without supplying `university_ids` can therefore re-expose previously stored allowed universities. Treat this as a data-consistency caveat and send `university_ids` explicitly when switching restricted/unrestricted.

23. **Offer list/detail `match_score` uses current skills, application score is frozen.**
    * Offer responses compute `match_score` on the fly from the student's skills at request time (and `null` if offer has no skills).
    * An `Application` stores the score computed at apply time; later skill changes do not update stored application scores. Ranking in company applicant lists uses the stored score.

24. **`StudentOfferList` omits `updated_at`; `CompanyOfferList` omits `description`/`company`/`updated_at`.**
    * Frontends sharing one offer card component should not assume identical fields across student list, company list, and detail payloads.

25. **Application history ordering.**
    * `ApplicationStatusHistory` has no explicit `Meta.ordering`; it inherits `BaseModel.Meta.ordering = ["-created_at"]`. The response is therefore newest first under normal model inheritance, but the API relies on inherited ordering rather than an explicit history-specific order. When two rows share the same timestamp (fast successive changes), relative order is not guaranteed.

### 7.3 Unclear / needs product or engineering confirmation

* **`POST /api/v1/skills` routing:** should `SkillCreateView` be merged into `SkillListView` (or the duplicate route removed/reordered) so admin skill creation returns the documented 201 instead of 405? Until fixed, the only API way to create a skill is `POST /api/v1/catalog/import` with `type=skills`.
* **Intended duplicate-skill status:** should duplicates always be `400 validation_error`, always `409 duplicate_entry`, or is the two-layer 400/409 split intentional? Currently both paths exist (for the reachable PATCH, and for POST once routed).
* **Intended anonymous/permission behavior on `GET /offers/{offer_id}`:** OpenAPI says 401/403, real code returns 500 for anonymous; object-level permission is never invoked. Pick one policy (likely 401 for anonymous, 404 for non-visible offers) and align view/service/permission.
* **Inconsistent 403 vs 404 on application resources:** detail/candidate hide inaccessible applications as 404, status update reveals their existence with 403. Decide whether that difference is intentional.
* **Pagination contract for frontend:** should catalog/CV/skills arrays remain plain arrays or become paginated? OpenAPI currently disagrees with runtime on catalog lists and skills.
* **`cover_letter` length enforcement:** serializer says 3000, actual endpoint accepts longer. Either enforce in the view/service or document the absence of a limit.
* **Profile auto-creation consistency:** students/companies auto-create profiles on their own profile endpoints, but offer/company endpoints assume they already exist and can 500. The API should either consistently auto-create or return a defined 409/404/422 error.
* **Candidate schema in OpenAPI:** add the real nested response shape or document it as free-form.
* **GitHub 404 with cached snapshot:** currently returns 404 rather than falling back to stale data; confirm whether that is desired (renamed/deleted GitHub accounts could cause the UI to lose the cached display until the username is changed).

---

*End of document.*

