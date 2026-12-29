# Contributing to s3Dgraphy

s3Dgraphy is the library that holds the language of Extended Matrix (EM) and the
operations on its graph. This page says what belongs here, what belongs
elsewhere, and how to ask for a word the language does not have. For every other
way to take part, start from
[Contributing to Extended Matrix](https://docs.extendedmatrix.org/en/1.6/onboarding.html).

## What belongs here

- **The language**: the ontology (`em.ttl`) and its alignment with CIDOC CRM, the
  node and connections datamodels, the qualia (the properties), the glyphs and
  the visual rules.
- **The grammar of the mappings**: the keys a mapping file may use, and the
  readers that follow them.
- **The operations on the graph**: create, connect, query, validate, merge, import
  and export.
- **The pointers** to the vocabularies, not their content.

## What belongs elsewhere

| You have | It goes to |
|---|---|
| the mapping of a data provider (the tables of a database, an XML format), the rules of a community | [em-profiles](https://github.com/ExtendedMatrix/em-profiles) |
| a list of terms | [vocabularies](https://github.com/ExtendedMatrix/vocabularies) |
| code that serves one tool only | that tool: [EMStudio](https://github.com/ExtendedMatrix/EMStudio), EM-tools… |
| a plugin, a connector, a computation (interpolations, terrain models, spatial statistics) | [em-extensions](https://github.com/ExtendedMatrix/em-extensions) |

If you bring data, read
[the data provider's guide](https://github.com/ExtendedMatrix/em-profiles/blob/main/docs/data-provider.md)
first: a mapping needs no programming.

## Asking for a quale, a class or a relation

A mapping cannot invent a word: no other tool would read it. Open an issue with
one of the two forms:

- [Ask for a quale](https://github.com/ExtendedMatrix/s3Dgraphy/issues/new?template=quale_request.yml):
  a property of a thing, as the diameter of a rim;
- [Ask for a class or a relation](https://github.com/ExtendedMatrix/s3Dgraphy/issues/new?template=class_or_relation_request.yml):
  a kind of node, or a link between two.

A definition and two or three real examples matter more than the CIDOC class,
which we can look for together. The editor of EM decides. In the meantime the
column stays in your database, in `excluded_columns`, with a note of status
`missing`.

## Sending a change

1. Open an issue first, unless it is a small correction.
2. Branch from the current development branch, and keep to one subject.
3. Install with `pip install -e ".[dev]"` and run the tests with
   `PYTHONPATH=src python -m pytest tests -q`. Your change must add no new failure.
4. If you touch the datamodels or the ontology, follow
   [the update procedure](docs/mapping-update-procedure.rst): a change of a
   datamodel raises its version.
5. Update the documentation and `CHANGELOG.md` in the same pull request.

By contributing you agree that your work is released under the licence of this
repository ([LICENSE](LICENSE)).
