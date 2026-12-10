# Migrations

The application creates the development schema automatically for SQLite. Production deployments should use Alembic migrations against PostgreSQL before starting the API. The model contract is defined in `backend/app/models/__init__.py` and the initial relational contract remains documented in `database/init.sql`.

Revision `0001_initial` uses the ten-table schema from commit `79f8d9d`. Existing installations keep their recorded revision and data. Fresh installations get the foreign-key names and server defaults declared by later migrations when those revisions run. Older metadata-created installations may have unnamed or database-named foreign keys on the catalog course, concept parent and syllabus version, and study-plan item course and syllabus version. The constrained columns and targets are the same. ORM-created schemas also use a generated or unnamed key for the historical question's source resource.

Server defaults can therefore differ for direct SQL inserts. For example, migrations supply the token version, course origin, and study-plan activity type when an insert omits them. ORM-created tables generally rely on Python defaults for these fields. Downgrade across `0017_nullable_exam_year` requires every retained question to have a year.
