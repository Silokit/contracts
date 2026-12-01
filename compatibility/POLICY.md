# Compatibility and deprecation

- **0.x:** may break between minor versions. Every break gets a changelog entry and migration note.
- **From 1.0:** breaking changes need a new major version, migration guidance and BDFL approval.
- **Breaking:** removing or renaming a field; adding a required field; narrowing a type; changing
  meaning, rounding, hashing or a state transition; removing an enum value or endpoint.
- **Enums:** adding a value to a response or event enum is breaking unless the schema says consumers
  must handle unknown values.
- **Strictness:** producers and servers validate against closed schemas. Within a major version,
  event consumers and API clients ignore unknown fields; they validate with the producer's version
  when strict validation is needed. Unknown enum values fail safely and never authorize money movement.
- **Events:** a breaking payload change creates a new `.vN` file. Publish both during migration.
- **Deprecation:** mark `deprecated: true`, name the replacement, and keep it for at least one minor
  release and 180 days after 1.0, except for urgent security fixes.
- **Pinning:** every SDK pins an exact contracts version.
