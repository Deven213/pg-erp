# Existing database schema (read-only inspection)

Generated: 2026-12-02 22:01 UTC by `scripts/inspect_db.py`; connection details omitted.

- Database name: `postgres` · PostgreSQL 17.12
- SSL in use on this connection: **False** · session read-only: **on**
- Schemas (non-system): public
- Supabase Auth users (auth.users): 0
- Tables found: **14**

| Schema | Table | Rows | RLS |
|---|---|---|---|
| public | alembic_version | 1 | on |
| public | auth_sessions | 2 | on |
| public | beds | 0 | on |
| public | buildings | 0 | on |
| public | floors | 0 | on |
| public | permissions | 0 | on |
| public | properties | 0 | on |
| public | role_permissions | 0 | on |
| public | roles | 5 | on |
| public | room_amenities | 0 | on |
| public | rooms | 0 | on |
| public | tenants | 1 | on |
| public | user_roles | 1 | on |
| public | users | 1 | on |

## public.alembic_version

| Column | Type | Null | Default |
|---|---|---|---|
| version_num | character varying(32) | NO |  |

Constraints:
- `alembic_version_pkc` (p): PRIMARY KEY (version_num)

Indexes:
- `alembic_version_pkc`: CREATE UNIQUE INDEX alembic_version_pkc ON public.alembic_version USING btree (version_num)

## public.auth_sessions

| Column | Type | Null | Default |
|---|---|---|---|
| id | uuid | NO |  |
| user_id | uuid | NO |  |
| refresh_token_hash | text | NO |  |
| device_info | text | YES |  |
| ip_address | inet | YES |  |
| expires_at | timestamp with time zone | NO |  |
| revoked_at | timestamp with time zone | YES |  |
| created_at | timestamp with time zone | NO | now() |
| is_deleted | boolean | NO | false |

Constraints:
- `auth_sessions_user_id_fkey` (f): FOREIGN KEY (user_id) REFERENCES users(id)
- `auth_sessions_pkey` (p): PRIMARY KEY (id)
- `auth_sessions_refresh_token_hash_key` (u): UNIQUE (refresh_token_hash)

Indexes:
- `auth_sessions_pkey`: CREATE UNIQUE INDEX auth_sessions_pkey ON public.auth_sessions USING btree (id)
- `auth_sessions_refresh_token_hash_key`: CREATE UNIQUE INDEX auth_sessions_refresh_token_hash_key ON public.auth_sessions USING btree (refresh_token_hash)

## public.beds

| Column | Type | Null | Default |
|---|---|---|---|
| id | uuid | NO |  |
| room_id | uuid | NO |  |
| bed_number | character varying(30) | NO |  |
| bed_type | character varying(50) | NO |  |
| monthly_rent | numeric | NO |  |
| status | character varying(20) | NO | 'available'::character varying |
| is_deleted | boolean | NO | false |
| created_at | timestamp with time zone | NO | now() |
| updated_at | timestamp with time zone | NO | now() |

Constraints:
- `beds_monthly_rent_check` (c): CHECK ((monthly_rent >= (0)::numeric))
- `beds_status_check` (c): CHECK (((status)::text = ANY ((ARRAY['available'::character varying, 'occupied'::character varying, 'reserved'::character varying, 'maintenance'::character varying, 'inactive'::character varying])::text[])))
- `beds_room_id_fkey` (f): FOREIGN KEY (room_id) REFERENCES rooms(id)
- `beds_pkey` (p): PRIMARY KEY (id)

Indexes:
- `beds_active_number_unique`: CREATE UNIQUE INDEX beds_active_number_unique ON public.beds USING btree (room_id, bed_number) WHERE (is_deleted = false)
- `beds_pkey`: CREATE UNIQUE INDEX beds_pkey ON public.beds USING btree (id)

## public.buildings

| Column | Type | Null | Default |
|---|---|---|---|
| id | uuid | NO |  |
| property_id | uuid | NO |  |
| building_name | character varying(100) | NO |  |
| building_code | character varying(50) | NO |  |
| total_floors | integer | NO |  |
| description | text | YES |  |
| status | character varying(20) | NO | 'active'::character varying |
| is_deleted | boolean | NO | false |
| created_at | timestamp with time zone | NO | now() |

Constraints:
- `buildings_total_floors_check` (c): CHECK ((total_floors >= 0))
- `buildings_property_id_fkey` (f): FOREIGN KEY (property_id) REFERENCES properties(id)
- `buildings_pkey` (p): PRIMARY KEY (id)

Indexes:
- `buildings_active_code_unique`: CREATE UNIQUE INDEX buildings_active_code_unique ON public.buildings USING btree (property_id, building_code) WHERE (is_deleted = false)
- `buildings_pkey`: CREATE UNIQUE INDEX buildings_pkey ON public.buildings USING btree (id)

## public.floors

| Column | Type | Null | Default |
|---|---|---|---|
| id | uuid | NO |  |
| building_id | uuid | NO |  |
| floor_number | integer | NO |  |
| floor_name | character varying(50) | NO |  |
| total_rooms | integer | NO |  |
| is_deleted | boolean | NO | false |
| created_at | timestamp with time zone | NO | now() |

Constraints:
- `floors_total_rooms_check` (c): CHECK ((total_rooms >= 0))
- `floors_building_id_fkey` (f): FOREIGN KEY (building_id) REFERENCES buildings(id)
- `floors_pkey` (p): PRIMARY KEY (id)

Indexes:
- `floors_active_number_unique`: CREATE UNIQUE INDEX floors_active_number_unique ON public.floors USING btree (building_id, floor_number) WHERE (is_deleted = false)
- `floors_pkey`: CREATE UNIQUE INDEX floors_pkey ON public.floors USING btree (id)

## public.permissions

| Column | Type | Null | Default |
|---|---|---|---|
| id | uuid | NO |  |
| permission_key | character varying(100) | NO |  |
| module | character varying(100) | NO |  |
| description | text | YES |  |
| created_at | timestamp with time zone | NO | now() |
| is_deleted | boolean | NO | false |

Constraints:
- `permissions_pkey` (p): PRIMARY KEY (id)
- `permissions_permission_key_key` (u): UNIQUE (permission_key)

Indexes:
- `permissions_permission_key_key`: CREATE UNIQUE INDEX permissions_permission_key_key ON public.permissions USING btree (permission_key)
- `permissions_pkey`: CREATE UNIQUE INDEX permissions_pkey ON public.permissions USING btree (id)

## public.properties

| Column | Type | Null | Default |
|---|---|---|---|
| id | uuid | NO |  |
| tenant_id | uuid | NO |  |
| property_name | character varying(200) | NO |  |
| property_code | character varying(50) | NO |  |
| address | text | NO |  |
| city | character varying(100) | NO |  |
| state | character varying(100) | NO |  |
| pincode | character varying(10) | NO |  |
| property_type | character varying(50) | NO |  |
| description | text | YES |  |
| image_url | text | YES |  |
| status | character varying(20) | NO | 'active'::character varying |
| is_deleted | boolean | NO | false |
| created_at | timestamp with time zone | NO | now() |
| updated_at | timestamp with time zone | NO | now() |

Constraints:
- `properties_tenant_id_fkey` (f): FOREIGN KEY (tenant_id) REFERENCES tenants(id)
- `properties_pkey` (p): PRIMARY KEY (id)

Indexes:
- `properties_active_code_unique`: CREATE UNIQUE INDEX properties_active_code_unique ON public.properties USING btree (tenant_id, property_code) WHERE (is_deleted = false)
- `properties_pkey`: CREATE UNIQUE INDEX properties_pkey ON public.properties USING btree (id)

## public.role_permissions

| Column | Type | Null | Default |
|---|---|---|---|
| id | uuid | NO |  |
| role_id | uuid | NO |  |
| permission_id | uuid | NO |  |
| is_deleted | boolean | NO | false |

Constraints:
- `role_permissions_permission_id_fkey` (f): FOREIGN KEY (permission_id) REFERENCES permissions(id)
- `role_permissions_role_id_fkey` (f): FOREIGN KEY (role_id) REFERENCES roles(id)
- `role_permissions_pkey` (p): PRIMARY KEY (id)

Indexes:
- `role_permissions_active_unique`: CREATE UNIQUE INDEX role_permissions_active_unique ON public.role_permissions USING btree (role_id, permission_id) WHERE (is_deleted = false)
- `role_permissions_pkey`: CREATE UNIQUE INDEX role_permissions_pkey ON public.role_permissions USING btree (id)

## public.roles

| Column | Type | Null | Default |
|---|---|---|---|
| id | uuid | NO |  |
| name | character varying(50) | NO |  |
| description | text | YES |  |
| created_at | timestamp with time zone | NO | now() |
| is_deleted | boolean | NO | false |

Constraints:
- `roles_pkey` (p): PRIMARY KEY (id)
- `roles_name_key` (u): UNIQUE (name)

Indexes:
- `roles_name_key`: CREATE UNIQUE INDEX roles_name_key ON public.roles USING btree (name)
- `roles_pkey`: CREATE UNIQUE INDEX roles_pkey ON public.roles USING btree (id)

## public.room_amenities

| Column | Type | Null | Default |
|---|---|---|---|
| id | uuid | NO |  |
| room_id | uuid | NO |  |
| amenity_name | character varying(100) | NO |  |
| description | text | YES |  |
| is_deleted | boolean | NO | false |
| created_at | timestamp with time zone | NO | now() |

Constraints:
- `room_amenities_room_id_fkey` (f): FOREIGN KEY (room_id) REFERENCES rooms(id)
- `room_amenities_pkey` (p): PRIMARY KEY (id)

Indexes:
- `room_amenities_active_name_unique`: CREATE UNIQUE INDEX room_amenities_active_name_unique ON public.room_amenities USING btree (room_id, amenity_name) WHERE (is_deleted = false)
- `room_amenities_pkey`: CREATE UNIQUE INDEX room_amenities_pkey ON public.room_amenities USING btree (id)

## public.rooms

| Column | Type | Null | Default |
|---|---|---|---|
| id | uuid | NO |  |
| floor_id | uuid | NO |  |
| room_number | character varying(30) | NO |  |
| room_type | character varying(50) | NO |  |
| capacity | integer | NO |  |
| monthly_rent | numeric | NO |  |
| description | text | YES |  |
| status | character varying(20) | NO | 'active'::character varying |
| is_deleted | boolean | NO | false |
| created_at | timestamp with time zone | NO | now() |
| updated_at | timestamp with time zone | NO | now() |

Constraints:
- `rooms_capacity_check` (c): CHECK ((capacity > 0))
- `rooms_monthly_rent_check` (c): CHECK ((monthly_rent >= (0)::numeric))
- `rooms_floor_id_fkey` (f): FOREIGN KEY (floor_id) REFERENCES floors(id)
- `rooms_pkey` (p): PRIMARY KEY (id)

Indexes:
- `rooms_active_number_unique`: CREATE UNIQUE INDEX rooms_active_number_unique ON public.rooms USING btree (floor_id, room_number) WHERE (is_deleted = false)
- `rooms_pkey`: CREATE UNIQUE INDEX rooms_pkey ON public.rooms USING btree (id)

## public.tenants

| Column | Type | Null | Default |
|---|---|---|---|
| id | uuid | NO |  |
| business_name | character varying(200) | NO |  |
| owner_name | character varying(150) | NO |  |
| email | character varying(255) | NO |  |
| phone | character varying(20) | YES |  |
| address | text | YES |  |
| city | character varying(100) | YES |  |
| state | character varying(100) | YES |  |
| status | character varying(20) | NO | 'active'::character varying |
| is_deleted | boolean | NO | false |
| created_at | timestamp with time zone | NO | now() |
| updated_at | timestamp with time zone | NO | now() |

Constraints:
- `tenants_pkey` (p): PRIMARY KEY (id)

Indexes:
- `tenants_pkey`: CREATE UNIQUE INDEX tenants_pkey ON public.tenants USING btree (id)

## public.user_roles

| Column | Type | Null | Default |
|---|---|---|---|
| id | uuid | NO |  |
| user_id | uuid | NO |  |
| role_id | uuid | NO |  |
| tenant_id | uuid | NO |  |
| created_at | timestamp with time zone | NO | now() |
| is_deleted | boolean | NO | false |

Constraints:
- `user_roles_role_id_fkey` (f): FOREIGN KEY (role_id) REFERENCES roles(id)
- `user_roles_tenant_id_fkey` (f): FOREIGN KEY (tenant_id) REFERENCES tenants(id)
- `user_roles_user_id_tenant_id_fkey` (f): FOREIGN KEY (user_id, tenant_id) REFERENCES users(id, tenant_id)
- `user_roles_pkey` (p): PRIMARY KEY (id)

Indexes:
- `user_roles_active_unique`: CREATE UNIQUE INDEX user_roles_active_unique ON public.user_roles USING btree (user_id, role_id, tenant_id) WHERE (is_deleted = false)
- `user_roles_pkey`: CREATE UNIQUE INDEX user_roles_pkey ON public.user_roles USING btree (id)

## public.users

| Column | Type | Null | Default |
|---|---|---|---|
| id | uuid | NO |  |
| tenant_id | uuid | NO |  |
| full_name | character varying(150) | NO |  |
| email | character varying(255) | NO |  |
| mobile_number | character varying(20) | NO |  |
| password_hash | text | NO |  |
| profile_image | text | YES |  |
| is_active | boolean | NO | true |
| is_verified | boolean | NO | false |
| last_login_at | timestamp with time zone | YES |  |
| created_at | timestamp with time zone | NO | now() |
| updated_at | timestamp with time zone | NO | now() |
| is_deleted | boolean | NO | false |

Constraints:
- `users_tenant_id_fkey` (f): FOREIGN KEY (tenant_id) REFERENCES tenants(id)
- `users_pkey` (p): PRIMARY KEY (id)
- `users_email_key` (u): UNIQUE (email)
- `users_mobile_number_key` (u): UNIQUE (mobile_number)

Indexes:
- `users_email_key`: CREATE UNIQUE INDEX users_email_key ON public.users USING btree (email)
- `users_id_tenant_id_unique`: CREATE UNIQUE INDEX users_id_tenant_id_unique ON public.users USING btree (id, tenant_id)
- `users_mobile_number_key`: CREATE UNIQUE INDEX users_mobile_number_key ON public.users USING btree (mobile_number)
- `users_pkey`: CREATE UNIQUE INDEX users_pkey ON public.users USING btree (id)

## Comparison with backend models (app/models.py)

- No differences found.
