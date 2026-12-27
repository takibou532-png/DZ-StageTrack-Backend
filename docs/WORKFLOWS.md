# DZ-StageTrack — Workflows

> Scope: end-to-end behaviour **as implemented** in the backend (views → services → repositories → models).
> API request/response details and known discrepancies are in `docs/API.md`; models and relations are in `docs/MODELS.md`.
> All diagrams use Mermaid and describe real code paths. Known bugs/quirks are called out in the accompanying notes rather than hidden.

---

## 1. Use cases for the three roles

Three roles exist in the system: **student**, **company**, and **admin**. Students and companies can self-register through the API; admin accounts are created outside the public API (Django admin/management) and then log in through the same JWT login endpoint. Catalog reads are available to any active authenticated user, while catalog writes and import are admin-only.

> **Known routing defect (documented in `docs/API.md` §6–§7):** `POST /api/v1/skills` is shadowed by `SkillListView` in `apps/catalog/urls.py` and currently returns `405` for an authenticated admin. The only working API path to create/upsert skills is `POST /api/v1/catalog/import` with `type=skills`; `PATCH`/`DELETE /api/v1/skills/{skill_id}` work normally.

```mermaid
flowchart TB
    VIS["Visitor"]
    STU(["Student"])
    COM(["Company"])
    ADM(["Admin"])

    subgraph COMMON["Common authenticated use cases"]
        UC_LOGIN["Login, refresh token, logout, view me"]
        UC_CATALOG["Read catalog lists: universities, specialties, skills"]
    end

    subgraph STUDENT["Student use cases"]
        S_REG["Register as student"]
        S_PROFILE["Manage profile, skills and CV"]
        S_GITHUB["Set GitHub username and refresh GitHub data"]
        S_OFFERS["Browse and filter offers with match score"]
        S_APPLY["Apply to a visible offer"]
        S_APPS["Track own applications and status history"]
    end

    subgraph COMPANY["Company use cases"]
        C_REG["Register as company"]
        C_PROFILE["Manage company profile"]
        C_OFFERS["Create and edit own offers"]
        C_LIFECYCLE["Publish or close own offers"]
        C_APPLICANTS["List applicants for an own offer, ranked by score"]
        C_REVIEW["View application detail and candidate snapshot"]
        C_STATUS["Change application status with optional note"]
    end

    subgraph ADMIN["Admin use cases"]
        A_SKILLS["View, update and delete skills"]
        A_IMPORT["Import universities, specialties or skills from CSV/JSON"]
    end

    VIS --> UC_LOGIN
    VIS --> S_REG
    VIS --> C_REG
    S_REG --> UC_LOGIN
    C_REG --> UC_LOGIN

    STU --> UC_LOGIN
    STU --> UC_CATALOG
    STU --> S_PROFILE
    STU --> S_GITHUB
    STU --> S_OFFERS
    STU --> S_APPS
    S_OFFERS --> S_APPLY
    S_APPLY --> S_APPS

    COM --> UC_LOGIN
    COM --> UC_CATALOG
    COM --> C_PROFILE
    COM --> C_OFFERS
    COM --> C_LIFECYCLE
    COM --> C_APPLICANTS
    COM --> C_REVIEW
    COM --> C_STATUS
    C_OFFERS --> C_LIFECYCLE
    S_APPLY -.-> C_APPLICANTS
    C_APPLICANTS --> C_REVIEW
    C_APPLICANTS --> C_STATUS

    ADM --> UC_LOGIN
    ADM --> UC_CATALOG
    ADM --> A_SKILLS
    ADM --> A_IMPORT
    A_SKILLS -.-> A_IMPORT
```

**Notes**

* A **student** registers via `/api/v1/auth/register/student`; the role is forced to `student`. A **company** registers via `/api/v1/auth/register/company`; the role is forced to `company`. Admins cannot self-register through the API.
* A **student** can create their profile/CV data and skills, then browse published, non-expired offers visible to their university (or all unrestricted offers if no university is set), apply once per offer, and follow their applications.
* A **company** creates offers which always start as `DRAFT`; publishing and closing use dedicated actions. A company sees applications only for its own offers and can move them through the defined status transitions.
* An **admin** manages the skill catalog and imports catalog files. Catalog reads are shared with all authenticated roles.

---

## 2. Authentication sequences: register, login, refresh

All three endpoints are public (`AllowAny`, no authentication class) and use the stricter `auth` throttle (`10/min` by default). Successful register/login responses contain `{access, refresh, user}`; the access token carries custom `role` and `email` claims.

### 2.1 Registration — `POST /api/v1/auth/register/student` or `/register/company`

The serializer checks field shape, email format, password length (minimum 8) and password confirmation. `AuthService.register` checks case-insensitive email uniqueness inside an atomic transaction, runs Django's configured password validators, creates the user with a normalized lowercase email and hashed password, and then issues access + refresh tokens. The view forces the role (`student` or `company`), ignoring any client-supplied role.

```mermaid
sequenceDiagram
    autonumber
    actor Client as Frontend
    participant View as Register view
    participant Ser as RegisterSerializer
    participant Auth as AuthService
    participant Repo as UserRepository
    participant DB as Database
    participant JWT as SimpleJWT

    Client->>View: POST email, password, password_confirm
    View->>Ser: is_valid
    alt invalid fields or password mismatch
        Ser-->>Client: 400 validation_error
    else valid payload
        Ser-->>View: validated_data
        View->>Auth: register email, password, forced role
        Auth->>Repo: email_exists case-insensitive
        Repo->>DB: SELECT user by email
        alt email already used
            Auth-->>Client: 409 email_already_used
        else email available
            Auth->>Auth: validate_password Django validators
            alt weak or invalid password
                Auth-->>Client: 400 validation_error
            else password accepted
                Auth->>Repo: create_user email, password, role
                Repo->>DB: INSERT user lowercased email, hashed password, role
                Auth->>JWT: RefreshToken.for_user and add role/email claims
                JWT-->>View: access + refresh
                View-->>Client: 201 access, refresh, user
            end
        end
    end
```

**Errors not shown as branches:** `429 rate_limited` from `AuthThrottle`; unexpected failures → `500 internal_error`.

### 2.2 Login — `POST /api/v1/auth/login`

`LoginSerializer` validates the email format and required password. `AuthService.authenticate` looks up the user case-insensitively, verifies the password, and only then checks `is_active`. Missing user and wrong password share the same `401 invalid_credentials` response to avoid account enumeration. An inactive account with a correct password returns `403 account_disabled`.

```mermaid
sequenceDiagram
    autonumber
    actor Client as Frontend
    participant View as LoginView
    participant Ser as LoginSerializer
    participant Auth as AuthService
    participant Repo as UserRepository
    participant DB as Database
    participant JWT as SimpleJWT

    Client->>View: POST email, password
    View->>Ser: is_valid
    alt missing or malformed fields
        Ser-->>Client: 400 validation_error
    else valid payload
        View->>Auth: authenticate email, password
        Auth->>Repo: get_by_email lowercase email
        Repo->>DB: SELECT user
        alt user missing or wrong password
            Auth-->>Client: 401 invalid_credentials
        else password correct but is_active false
            Auth-->>Client: 403 account_disabled
        else active user
            Auth->>JWT: issue access and refresh tokens
            Auth-->>View: tokens
            View-->>Client: 200 access, refresh, user
        end
    end
```

**Note:** `UPDATE_LAST_LOGIN` is `False`, so API login does not update `User.last_login`.

### 2.3 Refresh — `POST /api/v1/auth/refresh`

Refresh uses `TokenRefreshSerializer` (SimpleJWT). With `ROTATE_REFRESH_TOKENS=True` and `BLACKLIST_AFTER_ROTATION=True`, validating a refresh token rotates it: the old refresh token is blacklisted and a new refresh token is returned. The view then loads the user by the token's `user_id`, rejects missing/inactive users, rebuilds the access token with custom `role`/`email` claims, and returns the new access + refresh pair.

```mermaid
sequenceDiagram
    autonumber
    actor Client as Frontend
    participant View as RefreshView
    participant Ser as TokenRefreshSerializer
    participant JWT as SimpleJWT
    participant Repo as UserRepository
    participant DB as Database

    Client->>View: POST refresh
    View->>Ser: is_valid
    alt refresh field missing or malformed
        Ser-->>Client: 400 validation_error
    else field present but token invalid, expired or blacklisted
        Ser-->>Client: 401 invalid_credentials
    else token valid
        Ser->>JWT: validate, rotate refresh, blacklist old refresh
        JWT-->>View: new access + new refresh
        View->>JWT: parse new refresh token
        View->>Repo: get_by_id user_id
        Repo->>DB: SELECT user
        alt user missing or inactive
            View-->>Client: 401 invalid_credentials
        else active user
            View->>JWT: add role and email claims to new access token
            View-->>Client: 200 new access + new refresh
        end
    end
```

**Notes**

* The old refresh token is blacklisted during rotation and cannot be reused. Sending it again returns `401 invalid_credentials`.
* Logout (`POST /api/v1/auth/logout`) requires a valid access token plus a `refresh` body field and blacklists that refresh token via `AuthService.logout`; invalid/already-blacklisted tokens return `401 invalid_credentials`, success is `204`.

---

## 3. Student profile update and GitHub refresh

### 3.1 Student updates profile — `PATCH /api/v1/students/me`

`StudentProfileService.get_or_create_profile` ensures the student always has a profile. The update serializer validates `level`, `graduation_year` (2000–2040), Algerian mobile `phone` format, and field lengths. `university_id` / `specialty_id` are resolved to real records by the service; unknown UUIDs raise `409 invalid_reference`, and `null` clears the relation. Skills are managed separately by `GET/PUT /api/v1/students/me/skills` (atomic replacement of all `StudentSkill` rows; unknown skill IDs → `400 validation_error`). The actual profile serializer response **omits `skills`** (see `docs/API.md` §7), so the frontend should call `GET /api/v1/students/me/skills`.

```mermaid
sequenceDiagram
    autonumber
    actor Student as Student frontend
    participant View as StudentProfileView
    participant Ser as StudentProfileUpdateSerializer
    participant Svc as StudentProfileService
    participant Cat as University / Specialty ORM
    participant Repo as StudentProfileRepository
    participant DB as Database

    Student->>View: PATCH /students/me fields
    View->>Repo: get_or_create_for_user user_id
    Repo->>DB: SELECT or INSERT StudentProfile
    Repo-->>View: profile
    View->>Ser: is_valid partial=True
    alt validation failure
        Ser-->>Student: 400 validation_error
    else valid fields
        Ser-->>View: validated_data
        View->>Svc: update_profile profile, fields
        alt university_id or specialty_id provided
            Svc->>Cat: lookup by UUID
            alt referenced row missing
                Svc-->>Student: 409 invalid_reference
            else found or null to clear
                Svc->>Svc: set relation or None
            end
        end
        Svc->>Repo: update profile fields
        Repo->>DB: UPDATE students_studentprofile
        View->>View: serialize StudentProfile (no skills key)
        View-->>Student: 200 profile
    end
```

**Errors not shown:** `401 unauthorized` (anonymous), `403 forbidden` (non-student), `429 rate_limited`, accidental `500` for unexpected failures.

### 3.2 GitHub username and refresh with cache and failure fallback

* `GET /api/v1/students/me/github` reads the database only and never calls GitHub.
* `PUT /api/v1/students/me/github` validates the username (blank clears it). If the username is unchanged, nothing is deleted. If it changes or is cleared, the existing `GithubSnapshot` is deleted and `profile.github_synced_at` is reset to `null` inside a transaction. The response is the cached payload (empty arrays if no snapshot).
* `POST /api/v1/students/me/github/refresh` does the network refresh described below. **Cache TTL** is `GITHUB_CACHE_TTL_SECONDS` (default `300` seconds), checked against `snapshot.fetched_at`. A cache hit returns the snapshot with `stale=false` without calling GitHub.

```mermaid
sequenceDiagram
    autonumber
    actor Student as Student frontend
    participant View as GitHubRefreshView
    participant Svc as GitHubService
    participant SnapRepo as GithubSnapshotRepository
    participant DB as Database
    participant Client as GitHubClient
    participant GH as GitHub REST API

    Student->>View: POST /students/me/github/refresh
    View->>View: get_or_create StudentProfile
    View->>Svc: refresh profile
    alt no username stored
        Svc-->>Student: 422 business_rule_violation
    else stored username fails format validation
        Svc-->>Student: 400 validation_error
    else username valid
        Svc->>SnapRepo: get_by_student profile
        SnapRepo->>DB: SELECT GithubSnapshot
        alt snapshot exists and age < TTL
            Svc-->>Student: 200 cached snapshot, stale=false, no GitHub call
        else cache miss
            Svc->>Client: fetch_repositories username, etag
            Client->>GH: GET /users/username/repos?per_page=100&sort=updated<br/>optional Bearer token, If-None-Match, timeout 10s
            alt HTTP 200 with JSON list
                GH-->>Client: repo list + ETag
                Client-->>Svc: status OK
                Svc->>Svc: normalize repos and compute top_languages
                Svc->>SnapRepo: upsert snapshot atomically
                SnapRepo->>DB: INSERT or UPDATE repos, languages, fetched_at, etag
                Svc->>DB: UPDATE profile.github_synced_at = now
                Svc-->>Student: 200 fresh snapshot, stale=false
            else HTTP 304 Not Modified
                GH-->>Client: 304 + ETag
                Client-->>Svc: status NOT_MODIFIED
                alt snapshot exists
                    Svc->>SnapRepo: update_fetched_at snapshot, now
                    SnapRepo->>DB: UPDATE fetched_at only
                    Svc-->>Student: 200 snapshot, stale=false, synced_at unchanged
                else no snapshot
                    Svc-->>Student: 503 external_service_error
                end
            else HTTP 404 GitHub user not found
                GH-->>Client: 404
                Client-->>Svc: status USER_NOT_FOUND
                Svc-->>Student: 404 not_found generic handler message
            else 403, 429, 5xx, network error or non-list body
                GH-->>Client: error or invalid payload
                Client-->>Svc: status RATE_LIMITED or UNAVAILABLE
                alt cached snapshot exists
                    Svc-->>Student: 200 old snapshot, stale=true
                else no cached snapshot
                    Svc-->>Student: 503 external_service_error
                end
            end
        end
    end
```

**Notes**

* `normalize_repos` keeps `{name, description, url, language, stars, updated_at}` per repo.
* `top_languages` counts the main `language` of **non-fork** repos (repos without a language or fork are skipped), sorted by count descending then language name ascending.
* A GitHub `404` is **not** a stale-fallback case: it returns `404` even if an old snapshot exists.
* `304 Not Modified` updates `snapshot.fetched_at` (refreshing the cache TTL) but does not update `profile.github_synced_at`.
* Failure fallback (`stale=true`) covers GitHub `403`, `429`, other unexpected statuses, network `httpx.HTTPError`, invalid JSON, or a non-list JSON body.
* Company candidate views read the cached snapshot only (`GitHubService.get_candidate_github`), so a student must refresh the data before a company can see it.

---

## 4. Apply to an offer — `POST /api/v1/offers/{offer_id}/apply`

Access requires an authenticated student. The view first loads the student's profile (missing profile → `403 forbidden`) and reads `cover_letter` directly from `request.data` (the declared 3000-character serializer limit is not enforced on this path — see `docs/API.md` §7). `ApplicationService.apply` evaluates rules in a fixed order:

1. Offer missing or still `DRAFT` → `404 not_found` (generic handler message).
2. Offer is `CLOSED` or `deadline < today` → `400 offer_not_available`.
3. Student already has an application for this offer → `409 duplicate_application`.
4. Offer is restricted and the student's university is missing or not in `OfferAllowedUniversity` → `403 offer_restricted`.
5. Inside one database transaction: compute the match score from the student's current skills, insert the `Application` with status `RECEIVED` and stored `match_score`, insert the initial `ApplicationStatusHistory` row (`from_status=""`, `to_status="RECEIVED"`, `changed_by=student`, note `"Application created."`), commit, and return `201 ApplicationDetail`.

```mermaid
sequenceDiagram
    autonumber
    actor Student as Student frontend
    participant View as ApplyOfferView
    participant Svc as ApplicationService
    participant OfferRepo as InternshipOfferRepository
    participant AppRepo as ApplicationRepository
    participant HistRepo as ApplicationStatusHistoryRepository
    participant Match as MatchingService
    participant DB as Database

    Student->>View: POST /offers/offer_id/apply with optional cover_letter
    View->>DB: load StudentProfile for request.user
    alt no StudentProfile
        View-->>Student: 403 forbidden
    else profile exists
        View->>Svc: apply profile, offer_id, raw cover_letter
        Svc->>OfferRepo: get_by_id offer_id
        OfferRepo->>DB: SELECT InternshipOffer with company, skills, allowed universities
        alt offer missing or status DRAFT
            Svc-->>Student: 404 not_found
        else offer exists and is not DRAFT
            alt status CLOSED or deadline before today
                Svc-->>Student: 400 offer_not_available
            else offer is open
                Svc->>AppRepo: get_by_student_and_offer student, offer
                AppRepo->>DB: SELECT Application
                alt application already exists
                    Svc-->>Student: 409 duplicate_application
                else not yet applied
                    alt offer is restricted and student university missing or not allowed
                        Svc-->>Student: 403 offer_restricted
                    else allowed to apply
                        Svc->>Match: get_student_skill_ids profile
                        Svc->>Match: get_match_score student_skill_ids, offer
                        Note over Svc,DB: transaction.atomic
                        Svc->>AppRepo: create Application RECEIVED, match_score, cover_letter
                        AppRepo->>DB: INSERT Application unique student+offer
                        alt IntegrityError from concurrent duplicate
                            Svc-->>Student: 409 duplicate_application
                        else inserted
                            Svc->>HistRepo: create history "" -> RECEIVED, changed_by student, note
                            HistRepo->>DB: INSERT ApplicationStatusHistory
                            Svc->>AppRepo: get_by_id re-fetch with relations
                            AppRepo-->>Svc: Application
                            Svc-->>View: Application
                            View-->>Student: 201 ApplicationDetail with match_score and history
                        end
                    end
                end
            end
        end
    end
```

**Notes**

* The stored `Application.match_score` is a snapshot computed at apply time; later changes to the student's skills or the offer's skills do not update it.
* If the offer has no skills, the stored score is `null`.
* The unique constraint `unique_student_offer` backs the duplicate check against races.

---

## 5. Offer lifecycle state machine

Offers always start as `DRAFT` (the create service forces the status; there is no API path to create a published offer directly). Editing is allowed in `DRAFT` or `PUBLISHED`, but not in `CLOSED`. Deleting is allowed only in `DRAFT`. Publishing is `DRAFT → PUBLISHED` and validates business requirements; closing is `PUBLISHED → CLOSED`.

```mermaid
stateDiagram-v2
    [*] --> DRAFT : created via POST offers or companies me offers
    DRAFT --> DRAFT : PATCH edit fields, skills, universities
    DRAFT --> PUBLISHED : POST publish succeeds
    DRAFT --> [*] : DELETE draft
    PUBLISHED --> PUBLISHED : PATCH edit fields, skills, universities
    PUBLISHED --> CLOSED : POST close succeeds
    CLOSED --> [*]

    note right of DRAFT
        Publish requirements: company name set, title set,
        description set, deadline today or later, and at least
        one allowed university when is_restricted is true.
        Failure returns 422 business_rule_violation with details.missing.
    end note

    note right of PUBLISHED
        Visible to students only while status is PUBLISHED,
        deadline is today or later, and the offer is unrestricted
        or the student's university is allowed.
    end note

    note left of CLOSED
        Terminal state: PATCH, DELETE, publish and close are
        rejected with 409 invalid_transition.
    end note
```

**Transition rules and errors**

| Action | Allowed from | Result | Failure |
|---|---|---|---|
| Create (`POST /offers` or `/companies/me/offers`) | — | `DRAFT`, 201 | invalid IDs/fields → `400 validation_error` |
| Edit (`PATCH /companies/me/offers/{id}`) | `DRAFT`, `PUBLISHED` | unchanged state | `CLOSED` → `409 invalid_transition` (`details.status = "Cannot edit a closed offer."`) |
| Delete (`DELETE /companies/me/offers/{id}`) | `DRAFT` | removed, 204 | non-draft → `409 invalid_transition` (`"Only draft offers can be deleted."`); referenced by application → `409 resource_in_use` (edge case via `PROTECT`) |
| Publish (`POST /companies/me/offers/{id}/publish`) | `DRAFT` | `PUBLISHED`, 200 | non-draft → `409 invalid_transition`; missing requirements → `422 business_rule_violation` with `details.missing` (labels: `company name`, `title`, `description`, `deadline must be today or later`, `at least one allowed university`) |
| Close (`POST /companies/me/offers/{id}/close`) | `PUBLISHED` | `CLOSED`, 200 | non-published → `409 invalid_transition` (`"Only published offers can be closed."`) |

**Additional notes**

* `status` and `company` are stripped/forced by the service; clients cannot set them through update.
* Updating `is_restricted` to `false` **with** `university_ids` clears stored allowed universities. Setting `is_restricted=false` **without** `university_ids` leaves old `OfferAllowedUniversity` rows in the database (they have no effect while unrestricted); see `docs/API.md` §7.
* Only the owning company can access company offer endpoints; non-owned or missing offers return `404 "Offer not found."` (manual response).

---

## 6. Application lifecycle state machine

An application is created in `RECEIVED` (with an initial history row) and then moves through a fixed transition table. `ACCEPTED` and `REJECTED` are terminal. `ApplicationService.set_status` first rejects a status outside the enum, then locks the application row with `select_for_update()` inside a transaction, checks `can_transition_to`, updates `status`, and appends an `ApplicationStatusHistory` row in the same transaction. Both the owning student and the company owning the offer can call `PATCH /api/v1/applications/{id}/status` if they pass access control; the transition table itself does not differ by role.

```mermaid
stateDiagram-v2
    [*] --> RECEIVED : initial history row on apply
    RECEIVED --> IN_REVIEW : PATCH status
    RECEIVED --> REJECTED : PATCH status
    IN_REVIEW --> INTERVIEW : PATCH status
    IN_REVIEW --> REJECTED : PATCH status
    INTERVIEW --> ACCEPTED : PATCH status
    INTERVIEW --> REJECTED : PATCH status
    ACCEPTED --> [*]
    REJECTED --> [*]

    note right of ACCEPTED
        Terminal state: no outgoing transitions
    end note
    note right of REJECTED
        Terminal state: no outgoing transitions
    end note
```

**Rules and errors**

* Request body: `status` (required) and optional `note` (blank allowed). Missing/invalid field shape → `400 validation_error`.
* Unknown status value or a disallowed transition → `409 invalid_transition` (`"Invalid state transition."`).
* Application missing → `404 "Application not found."`; existing but inaccessible → `403 forbidden` (`"You do not have access to this resource."`).
* Row-level locking (`select_for_update`) and history insertion happen in one `transaction.atomic()` block; the response re-fetches the application so the newest history entry is included.
* History response order is newest first through inherited `BaseModel.Meta.ordering = ["-created_at"]`; history rows have no explicit ordering of their own.
* There are no direct jumps such as `RECEIVED → INTERVIEW`, `RECEIVED → ACCEPTED`, or `IN_REVIEW → ACCEPTED`; those all return `409 invalid_transition`.

---

## 7. Activity: filtering offers by university and calculating match score

When a student calls `GET /api/v1/offers`, the repository builds the visibility query and applies optional filters, the view paginates the result (default page size 20, maximum 100), and **then** calculates `match_score` in memory for the offers on the current page only. The list is ordered by `-created_at` (newest first), not by score. The student's skill IDs are fetched once per request via `MatchingService.get_student_skill_ids` (which uses `StudentSkillRepository.get_skill_ids`).

```mermaid
flowchart TD
    A["GET /api/v1/offers with optional query params"] --> B{"IsStudent permission passes?"}
    B -- no --> B401["401 unauthorized or 403 forbidden"]
    B -- yes --> C["Load StudentProfile.objects.get user<br/>missing profile causes 500"]
    C --> D["Base query:<br/>status = PUBLISHED AND deadline >= today"]
    D --> E{"student_profile.university_id is set?"}
    E -- yes --> F["Filter:<br/>is_restricted = false<br/>OR is_restricted = true AND allowed university matches student's university<br/>distinct"]
    E -- no --> G["Filter: is_restricted = false only"]
    F --> H["Apply optional filters"]
    G --> H
    H --> H1["type exact<br/>wilaya iexact<br/>is_remote exact bool<br/>search on title, description, company name icontains<br/>skills: any matching offer_skills.skill_id, distinct"]
    H1 --> I["Order by -created_at<br/>paginate page_size default 20 max 100"]
    I --> J["Load student's skill IDs once:<br/>MatchingService.get_student_skill_ids"]
    J --> K["For each offer on current page:<br/>MatchingService.get_match_score"]
    K --> L{"Offer has at least one skill?"}
    L -- no --> L0["match_score = null"]
    L -- yes --> M["offer_skills = list of skill_id and Skill.points<br/>total_points = sum of all offer skill points<br/>student_points = sum of points for skills the student has"]
    M --> N{"total_points equals 0?"}
    N -- yes --> N0["score = Decimal 0.00"]
    N -- no --> O["score = student_points / total_points * 100<br/>quantize to 0.01 with ROUND_HALF_UP"]
    N0 --> P["Attach match_score in memory<br/>not stored by list or detail"]
    O --> P
    L0 --> P
    P --> Q["Return paginated StudentOfferList<br/>newest first, scores on current page only"]
```

**Notes**

* **University visibility:** a student with a university sees every unrestricted offer plus restricted offers whose `OfferAllowedUniversity` includes that university. A student without a university sees only unrestricted offers. `distinct()` is applied to avoid duplicates from the join.
* **Filter behaviour:** unknown `type`/`status` strings are not rejected — they simply match nothing. `wilaya` is case-insensitive exact. `is_remote` is `True` only when the query value lowercased equals `"true"`, otherwise `False` when the parameter is present. `skills` is split on commas and matches offers having **any** of those skill IDs.
* **Score formula:** if the offer has no skills → `null`. Otherwise `total_points = Σ points` of all offer skills and `student_points = Σ points` of offer skills the student also has. If `total_points == 0`, the pure function returns `Decimal("0.00")` (normal data cannot hit this because `Skill.points` is constrained to 1–100). Otherwise `Decimal(str((student_points / total_points) * 100)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)`.
* **Where scores are computed:**
  * `GET /api/v1/offers` — live score for each offer on the current page, after pagination.
  * `GET /api/v1/offers/{offer_id}` (student branch) — live score for the single visible offer; a student only gets it if the offer is `PUBLISHED`, not past deadline, and visible under the same restricted/university rule.
  * `POST /api/v1/offers/{offer_id}/apply` — score computed at apply time and stored in `Application.match_score`.
  * Company applicant lists — use the stored `Application.match_score` and order by `match_score` descending with nulls last; they do not recalculate.
* The pure helper `rank_offers_for_student` exists in `apps/matching/scoring.py` but is not exposed by any API view; offer listing itself does not sort by score.

---

*End of document.*
