.. _change-log:

Change log
==========

*What changed in* ``em`` *between versions.* A plugin reads these numbers
through ``em_api_min`` / ``em_api_max`` in its manifest; they are the API's
own, distinct from s3dgraphy's and EMStudio's.

1.4.0 — 28 December 2026
------------------------

* ``PropertyView.range``: the two limits a value lies between (``{"min": 2.7,
  "max": 3.2}``, or one of the two), in ``PropertyView.unit``. The ``value`` of
  such a property is the text of its range («2.70–3.20»), never one number.
* A plugin that uses it declares ``em_api_min = "1.4"``.

1.3.0 — 22 December 2026
------------------------

* ``em.ai``: the models, given by the host (EMStudio through its bridge):
  ``sources()``, ``models(role)``, ``ask(text, role, model, system, context,
  job, json_schema)``, ``job``, ``usage``, ``deposit``. s3Dgraphy declares the
  interface (:class:`~s3dgraphy.em.host.AI`) and makes no network call; with
  no host that gives it, every call raises ``NotAvailable``.
* The permission ``models`` in ``[code.permissions]``: «may send text to the
  language models». A plugin calls ``em.ai.ask``, ``job`` or ``deposit`` only
  when it declares it (``EmError``, ``code = "no_models_permission"``,
  otherwise); ``sources()`` and ``models()`` stay free; the person's own code
  needs none. ``em.plugins.declares(plugin, permission)``.
* The «yes» to a third party's service is the person's, asked by the host in
  its own window: it is not an argument of ``em.ai.ask`` and nothing a plugin
  can call gives it. What a model writes into a room stays a proposal
  (``volatile``) until a person accepts it.
* A plugin that uses ``em.ai`` declares ``em_api_min = "1.3"`` (EMStudio also
  gives ``em.ai`` to an older s3Dgraphy).

1.2.0 — 19 November 2026
------------------------

* ``em.stamp(artifact, inputs=[…])`` and, in plugins, ``ctx.stamp``: the stamp
  of a derived artifact (:mod:`s3dgraphy.em.stamps`), the same in every host.
* Slots ``door.reader@2`` (folders, claimed extensions, a panel) and
  ``space.layer@1`` (a layer of the Space described by a read-only command).
  Slots have their own versions: a plugin for a newer slot sees that entry
  off, not itself.
* A plugin that uses ``ctx.stamp`` declares ``em_api_min = "1.2"``.

1.1.0 — 18 November 2026
------------------------

* ``em.plugins``: plugins loaded from disk, checked before running
  (``em_api_min``/``max``, the wheels' Python, the descriptor), ``setup(ctx)``
  / ``teardown(ctx)``.
* ``em.ext``: what the active plugins expose to the console (slot
  ``console@1``); ``em.help()`` lists their commands.
* The event ``document-saved``.
* Phase 2 slots drawn: ``inspector.section@1``, ``tabular.column@1``,
  ``statusbar@1``, ``space.tool@1``, ``panel@1`` (no change of the API number:
  slots have their own versions).
* EM Tools becomes a host: ``em`` in Blender reads EM Setup's active graph.

1.0.0 — 18 November 2026
------------------------

* ``em``: ``em.graph`` (views), ``em.vocab``, ``em.profiles``, ``em.write``
  (one act, one step, through the contract), ``em.extensions``, ``em.on`` /
  ``em.off``, ``em.app`` (selection, views, Space, commands, notify),
  ``em.open`` / ``em.use`` / ``em.save`` and ``python -m s3dgraphy.em run``.

Not yet numbered (this site)
----------------------------

* ``import em`` works as ``from s3dgraphy import em``, and ``python -m em``
  as ``python -m s3dgraphy.em``.
