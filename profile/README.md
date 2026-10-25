# profile/

Used by the **Claude Code pipeline** (the `apply` skill and the tools in `tools/`): put one candidate's
files here (`base_cv_fr.json`, `base_cv_en.json`, `master_profile.md`, `preferences.md`).

The **web app** does not use this folder: it has accounts, stores every profile in MongoDB
(`cv_maker.profile`, one document per user) and writes each user's working files to
`data/users/<user id>/profile/` with the same layout.
