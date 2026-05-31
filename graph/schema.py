"""Neo4j node labels, relationship types, constraints, and Qdrant config."""

# Node labels
COMPANY = "Company"
PERSON = "Person"
PATENT = "Patent"

# Relationship types
SUBSIDIARY_OF = "SUBSIDIARY_OF"
COMPETES_WITH = "COMPETES_WITH"
EMPLOYED_BY = "EMPLOYED_BY"
FILED_PATENT = "FILED_PATENT"

# Qdrant
VECTOR_SIZE = 128
COMPANIES_COLLECTION = "companies_v1"

_CONSTRAINTS = [
    "CREATE CONSTRAINT company_id IF NOT EXISTS FOR (c:Company) REQUIRE c.company_id IS UNIQUE",
    "CREATE CONSTRAINT person_id IF NOT EXISTS FOR (p:Person) REQUIRE p.person_id IS UNIQUE",
]


def setup(driver) -> None:
    """Create Neo4j constraints (idempotent)."""
    with driver.session() as session:
        for stmt in _CONSTRAINTS:
            session.run(stmt)
