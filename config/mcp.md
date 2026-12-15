# Public Transportation Planner MCP tools

This file is generated: do not edit it. Change the tools next to their handlers and run `scripts/api_docs.sh`. Every route is in [api.md](api.md).

Every tool POST /mcp offers. Written by scripts/api_docs.sh from the registered tools; do not edit by hand. A key sees the tools its role allows (adminOnly ones need an admin key), and a tool whose feature is switched off answers like one that does not exist. route is the HTTP route the tool stands for, with the same rules; http_only are the routes a key may call that have no tool, and why.

|  |  |
|---|---|
| Endpoint | `POST /mcp` |
| Transport | Streamable HTTP, stateless: one JSON-RPC message per POST, a JSON reply |
| Auth | Authorization: Bearer <API key> |

| Tool | Route | Who | What |
|---|---|---|---|
| [`admin_cancel_login_link`](#admin_cancel_login_link) | [`POST /api/admin/users/{user_id}/cancel-login-link`](api.md#post-apiadminusersuser_idcancel-login-link) | admin keys | Stop an account's login link working (admin) |
| [`admin_cancel_login_link_bulk`](#admin_cancel_login_link_bulk) | [`POST /api/bulk/admin/users/cancel-login-link`](api.md#post-apibulkadminuserscancel-login-link) | admin keys | Stop an account's login link working, for many at once (admin) |
| [`admin_copy_user_data`](#admin_copy_user_data) | [`POST /api/admin/users/{user_id}/copy-from`](api.md#post-apiadminusersuser_idcopy-from) | admin keys | Copy another account's data into this one (admin) |
| [`admin_create_invite_link`](#admin_create_invite_link) | [`POST /api/admin/invite-links`](api.md#post-apiadmininvite-links) | admin keys | Create an invite link (admin) |
| [`admin_create_mirror`](#admin_create_mirror) | [`POST /api/admin/mirrors`](api.md#post-apiadminmirrors) | admin keys | Mirror one account's data into another (admin) |
| [`admin_create_user`](#admin_create_user) | [`POST /api/admin/users`](api.md#post-apiadminusers) | admin keys | Create an account (admin) |
| [`admin_create_view_link`](#admin_create_view_link) | [`POST /api/admin/users/{user_id}/view-links`](api.md#post-apiadminusersuser_idview-links) | admin keys | Make a view link to an account (admin) |
| [`admin_delete_invite_link`](#admin_delete_invite_link) | [`POST /api/admin/invite-links/{link_id}/delete`](api.md#post-apiadmininvite-linkslink_iddelete) | admin keys | Delete an invite link (admin) |
| [`admin_delete_invite_link_bulk`](#admin_delete_invite_link_bulk) | [`POST /api/bulk/admin/invite-links/delete`](api.md#post-apibulkadmininvite-linksdelete) | admin keys | Delete an invite link, for many at once (admin) |
| [`admin_delete_mirror`](#admin_delete_mirror) | [`POST /api/admin/mirrors/{mirror_id}/delete`](api.md#post-apiadminmirrorsmirror_iddelete) | admin keys | End a mirror (admin) |
| [`admin_delete_user`](#admin_delete_user) | [`POST /api/admin/users/{user_id}/delete`](api.md#post-apiadminusersuser_iddelete) | admin keys | Delete an account (admin) |
| [`admin_delete_user_bulk`](#admin_delete_user_bulk) | [`POST /api/bulk/admin/users/delete`](api.md#post-apibulkadminusersdelete) | admin keys | Delete an account, for many at once (admin) |
| [`admin_fares_delete`](#admin_fares_delete) | [`POST /api/admin/fares/{country}/delete`](api.md#post-apiadminfarescountrydelete) | admin keys | Reset the shared fares for a country (admin) |
| [`admin_fares_list`](#admin_fares_list) | [`GET /api/admin/fares`](api.md#get-apiadminfares) | admin keys | List the shared fares (admin) |
| [`admin_fares_set`](#admin_fares_set) | [`POST /api/admin/fares/{country}/set`](api.md#post-apiadminfarescountryset) | admin keys | Set the shared fares for a country (admin) |
| [`admin_get_theme_defaults`](#admin_get_theme_defaults) | [`GET /api/admin/theme-defaults`](api.md#get-apiadmintheme-defaults) | admin keys | Default themes (admin) |
| [`admin_list_files`](#admin_list_files) | [`GET /api/admin/files`](api.md#get-apiadminfiles) | admin keys | List everyone's files (admin) |
| [`admin_list_invite_links`](#admin_list_invite_links) | [`GET /api/admin/invite-links`](api.md#get-apiadmininvite-links) | admin keys | List invite links (admin) |
| [`admin_list_mirrors`](#admin_list_mirrors) | [`GET /api/admin/mirrors`](api.md#get-apiadminmirrors) | admin keys | Mirrors between accounts (admin) |
| [`admin_list_user_sessions`](#admin_list_user_sessions) | [`GET /api/admin/users/{user_id}/sessions`](api.md#get-apiadminusersuser_idsessions) | admin keys | An account's signed-in devices (admin) |
| [`admin_list_users`](#admin_list_users) | [`GET /api/admin/users`](api.md#get-apiadminusers) | admin keys | List users (admin) |
| [`admin_list_view_links`](#admin_list_view_links) | [`GET /api/admin/users/{user_id}/view-links`](api.md#get-apiadminusersuser_idview-links) | admin keys | An account's view links (admin) |
| [`admin_reissue_login`](#admin_reissue_login) | [`POST /api/admin/users/{user_id}/reissue-login`](api.md#post-apiadminusersuser_idreissue-login) | admin keys | A new login link for an account (admin) |
| [`admin_rename_invite_link`](#admin_rename_invite_link) | [`POST /api/admin/invite-links/{link_id}/rename`](api.md#post-apiadmininvite-linkslink_idrename) | admin keys | Rename an invite link (admin) |
| [`admin_rename_user`](#admin_rename_user) | [`POST /api/admin/users/{user_id}/rename`](api.md#post-apiadminusersuser_idrename) | admin keys | Rename someone (admin) |
| [`admin_reset_two_factor`](#admin_reset_two_factor) | [`POST /api/admin/users/{user_id}/reset-two-factor`](api.md#post-apiadminusersuser_idreset-two-factor) | admin keys | Turn off an account's two-factor (admin) |
| [`admin_reset_two_factor_bulk`](#admin_reset_two_factor_bulk) | [`POST /api/bulk/admin/users/reset-two-factor`](api.md#post-apibulkadminusersreset-two-factor) | admin keys | Turn off an account's two-factor, for many at once (admin) |
| [`admin_restore_invite_link`](#admin_restore_invite_link) | [`POST /api/admin/invite-links/{link_id}/restore`](api.md#post-apiadmininvite-linkslink_idrestore) | admin keys | Undo deleting an invite link (admin) |
| [`admin_restore_invite_link_bulk`](#admin_restore_invite_link_bulk) | [`POST /api/bulk/admin/invite-links/restore`](api.md#post-apibulkadmininvite-linksrestore) | admin keys | Undo deleting an invite link, for many at once (admin) |
| [`admin_revoke_access`](#admin_revoke_access) | [`POST /api/admin/users/{user_id}/revoke-access`](api.md#post-apiadminusersuser_idrevoke-access) | admin keys | Revoke a user's access (admin) |
| [`admin_revoke_access_bulk`](#admin_revoke_access_bulk) | [`POST /api/bulk/admin/users/revoke-access`](api.md#post-apibulkadminusersrevoke-access) | admin keys | Revoke a user's access, for many at once (admin) |
| [`admin_revoke_invite_link`](#admin_revoke_invite_link) | [`POST /api/admin/invite-links/{link_id}/revoke`](api.md#post-apiadmininvite-linkslink_idrevoke) | admin keys | Switch off an invite link (admin) |
| [`admin_revoke_invite_link_bulk`](#admin_revoke_invite_link_bulk) | [`POST /api/bulk/admin/invite-links/revoke`](api.md#post-apibulkadmininvite-linksrevoke) | admin keys | Switch off an invite link, for many at once (admin) |
| [`admin_revoke_user_session`](#admin_revoke_user_session) | [`POST /api/admin/users/{user_id}/sessions/{session_id}/revoke`](api.md#post-apiadminusersuser_idsessionssession_idrevoke) | admin keys | Sign out one of an account's devices (admin) |
| [`admin_revoke_user_session_bulk`](#admin_revoke_user_session_bulk) | [`POST /api/bulk/admin/users/sessions/revoke`](api.md#post-apibulkadminuserssessionsrevoke) | admin keys | Sign out one of an account's devices, for many at once (admin) |
| [`admin_revoke_view_link`](#admin_revoke_view_link) | [`POST /api/admin/users/{user_id}/view-links/{link_id}/revoke`](api.md#post-apiadminusersuser_idview-linkslink_idrevoke) | admin keys | Stop an account's view link (admin) |
| [`admin_set_invite_link_limits`](#admin_set_invite_link_limits) | [`POST /api/admin/invite-links/{link_id}/limits`](api.md#post-apiadmininvite-linkslink_idlimits) | admin keys | Change an invite link's places and expiry (admin) |
| [`admin_set_theme_defaults`](#admin_set_theme_defaults) | [`POST /api/admin/theme-defaults`](api.md#post-apiadmintheme-defaults) | admin keys | Replace the default themes (admin) |
| [`admin_set_user_disabled`](#admin_set_user_disabled) | [`POST /api/admin/users/{user_id}/disabled`](api.md#post-apiadminusersuser_iddisabled) | admin keys | Disable or enable a user (admin) |
| [`admin_set_user_disabled_bulk`](#admin_set_user_disabled_bulk) | [`POST /api/bulk/admin/users/disabled`](api.md#post-apibulkadminusersdisabled) | admin keys | Disable or enable a user, for many at once (admin) |
| [`admin_set_user_expiry`](#admin_set_user_expiry) | [`POST /api/admin/users/{user_id}/expiry`](api.md#post-apiadminusersuser_idexpiry) | admin keys | Set when an account expires (admin) |
| [`admin_set_user_role`](#admin_set_user_role) | [`POST /api/admin/users/{user_id}/role`](api.md#post-apiadminusersuser_idrole) | admin keys | Change an account's role (admin) |
| [`admin_set_user_role_bulk`](#admin_set_user_role_bulk) | [`POST /api/bulk/admin/users/role`](api.md#post-apibulkadminusersrole) | admin keys | Change an account's role, for many at once (admin) |
| [`admin_set_user_theme`](#admin_set_user_theme) | [`POST /api/admin/users/{user_id}/theme`](api.md#post-apiadminusersuser_idtheme) | admin keys | Give an account a theme (admin) |
| [`admin_storage`](#admin_storage) | [`GET /api/admin/storage`](api.md#get-apiadminstorage) | admin keys | Storage for everyone (admin) |
| [`admin_switch_on_invite_link`](#admin_switch_on_invite_link) | [`POST /api/admin/invite-links/{link_id}/switch-on`](api.md#post-apiadmininvite-linkslink_idswitch-on) | admin keys | Switch an invite link back on (admin) |
| [`admin_switch_on_invite_link_bulk`](#admin_switch_on_invite_link_bulk) | [`POST /api/bulk/admin/invite-links/switch-on`](api.md#post-apibulkadmininvite-linksswitch-on) | admin keys | Switch an invite link back on, for many at once (admin) |
| [`admin_sync_mirror`](#admin_sync_mirror) | [`POST /api/admin/mirrors/{mirror_id}/sync`](api.md#post-apiadminmirrorsmirror_idsync) | admin keys | Bring a mirror up to date now (admin) |
| [`cancel_my_login_link`](#cancel_my_login_link) | [`POST /api/account/login-link/cancel`](api.md#post-apiaccountlogin-linkcancel) | any key | Stop your own login link working |
| [`create_my_login_link`](#create_my_login_link) | [`POST /api/account/login-link`](api.md#post-apiaccountlogin-link) | any key | A login link for yourself |
| [`fares_countries`](#fares_countries) | [`GET /api/fares/countries`](api.md#get-apifarescountries) | any key | Countries with default fares |
| [`fares_defaults`](#fares_defaults) | [`GET /api/fares/defaults`](api.md#get-apifaresdefaults) | any key | Default fares for a country |
| [`fares_delete`](#fares_delete) | [`POST /api/fares/{country}/delete`](api.md#post-apifarescountrydelete) | any key | Reset your fares for a country |
| [`fares_list`](#fares_list) | [`GET /api/fares`](api.md#get-apifares) | any key | List your fare overrides |
| [`fares_set`](#fares_set) | [`POST /api/fares/{country}/set`](api.md#post-apifarescountryset) | any key | Set your fares for a country |
| [`files_delete`](#files_delete) | [`POST /api/files/{file_id}/delete`](api.md#post-apifilesfile_iddelete) | any key | Delete a file |
| [`files_delete_bulk`](#files_delete_bulk) | [`POST /api/bulk/files/delete`](api.md#post-apibulkfilesdelete) | any key | Delete a file, for many at once |
| [`files_download_url`](#files_download_url) | [`GET /api/files/{file_id}/download`](api.md#get-apifilesfile_iddownload) | any key | Where to download a file |
| [`files_finish_upload`](#files_finish_upload) | [`POST /api/files/{file_id}/finish`](api.md#post-apifilesfile_idfinish) | any key | Finish an upload |
| [`files_get`](#files_get) | [`GET /api/files/{file_id}`](api.md#get-apifilesfile_id) | any key | One of your files |
| [`files_list`](#files_list) | [`GET /api/files`](api.md#get-apifiles) | any key | List your files |
| [`files_rename`](#files_rename) | [`POST /api/files/{file_id}/rename`](api.md#post-apifilesfile_idrename) | any key | Rename a file |
| [`files_restore`](#files_restore) | [`POST /api/files/{file_id}/restore`](api.md#post-apifilesfile_idrestore) | any key | Restore a deleted file |
| [`files_restore_bulk`](#files_restore_bulk) | [`POST /api/bulk/files/restore`](api.md#post-apibulkfilesrestore) | any key | Restore a deleted file, for many at once |
| [`files_start_upload`](#files_start_upload) | [`POST /api/files`](api.md#post-apifiles) | any key | Start uploading a file |
| [`get_place_search`](#get_place_search) | [`GET /api/account/place-search`](api.md#get-apiaccountplace-search) | any key | Your place search service |
| [`label_my_session`](#label_my_session) | [`POST /api/account/sessions/{session_id}/label`](api.md#post-apiaccountsessionssession_idlabel) | any key | Name one of your devices |
| [`list_my_sessions`](#list_my_sessions) | [`GET /api/account/sessions`](api.md#get-apiaccountsessions) | any key | Your signed-in devices |
| [`list_team`](#list_team) | [`GET /api/team`](api.md#get-apiteam) | any key | List team |
| [`local_rides`](#local_rides) | [`GET /api/journey/local`](api.md#get-apijourneylocal) | any key | Local rides and fares |
| [`mint_api_key`](#mint_api_key) | [`POST /api/keys/self/mint`](api.md#post-apikeysselfmint) | any key | Make a short-lived key for an agent |
| [`my_storage`](#my_storage) | [`GET /api/account/storage`](api.md#get-apiaccountstorage) | any key | Your storage |
| [`observations_add`](#observations_add) | [`POST /api/observations`](api.md#post-apiobservations) | any key | Log a price you saw |
| [`observations_delete`](#observations_delete) | [`POST /api/observations/{observation_id}/delete`](api.md#post-apiobservationsobservation_iddelete) | any key | Delete a price you logged |
| [`observations_delete_bulk`](#observations_delete_bulk) | [`POST /api/bulk/observations/delete`](api.md#post-apibulkobservationsdelete) | any key | Delete a price you logged, for many at once |
| [`observations_list`](#observations_list) | [`GET /api/observations`](api.md#get-apiobservations) | any key | List what you saw and what checks recorded |
| [`observations_outlook`](#observations_outlook) | [`GET /api/observations/outlook`](api.md#get-apiobservationsoutlook) | any key | What your observations say about a route |
| [`observations_restore`](#observations_restore) | [`POST /api/observations/{observation_id}/restore`](api.md#post-apiobservationsobservation_idrestore) | any key | Restore a deleted price |
| [`observations_restore_bulk`](#observations_restore_bulk) | [`POST /api/bulk/observations/restore`](api.md#post-apibulkobservationsrestore) | any key | Restore a deleted price, for many at once |
| [`observations_update`](#observations_update) | [`POST /api/observations/{observation_id}/update`](api.md#post-apiobservationsobservation_idupdate) | any key | Change a price you logged |
| [`paid_fares_add`](#paid_fares_add) | [`POST /api/paid-fares`](api.md#post-apipaid-fares) | any key | Log a fare you paid |
| [`paid_fares_delete`](#paid_fares_delete) | [`POST /api/paid-fares/{fare_id}/delete`](api.md#post-apipaid-faresfare_iddelete) | any key | Delete a paid fare |
| [`paid_fares_delete_bulk`](#paid_fares_delete_bulk) | [`POST /api/bulk/paid-fares/delete`](api.md#post-apibulkpaid-faresdelete) | any key | Delete a paid fare, for many at once |
| [`paid_fares_list`](#paid_fares_list) | [`GET /api/paid-fares`](api.md#get-apipaid-fares) | any key | List the fares you paid |
| [`paid_fares_restore`](#paid_fares_restore) | [`POST /api/paid-fares/{fare_id}/restore`](api.md#post-apipaid-faresfare_idrestore) | any key | Restore a deleted paid fare |
| [`paid_fares_restore_bulk`](#paid_fares_restore_bulk) | [`POST /api/bulk/paid-fares/restore`](api.md#post-apibulkpaid-faresrestore) | any key | Restore a deleted paid fare, for many at once |
| [`paid_fares_summary`](#paid_fares_summary) | [`GET /api/paid-fares/summary`](api.md#get-apipaid-faressummary) | any key | What your paid fares add up to |
| [`paid_fares_update`](#paid_fares_update) | [`POST /api/paid-fares/{fare_id}/update`](api.md#post-apipaid-faresfare_idupdate) | any key | Change a paid fare |
| [`plan_journey`](#plan_journey) | [`POST /api/journey/plan`](api.md#post-apijourneyplan) | any key | Plan a trip |
| [`rename_account`](#rename_account) | [`POST /api/account/rename`](api.md#post-apiaccountrename) | any key | Rename your account |
| [`resolve_place`](#resolve_place) | [`POST /api/places/resolve`](api.md#post-apiplacesresolve) | any key | Resolve a place |
| [`revoke_my_other_sessions`](#revoke_my_other_sessions) | [`POST /api/account/sessions/revoke-others`](api.md#post-apiaccountsessionsrevoke-others) | any key | Sign out all your devices |
| [`revoke_my_session`](#revoke_my_session) | [`POST /api/account/sessions/{session_id}/revoke`](api.md#post-apiaccountsessionssession_idrevoke) | any key | Sign out one of your devices |
| [`revoke_my_session_bulk`](#revoke_my_session_bulk) | [`POST /api/bulk/account/sessions/revoke`](api.md#post-apibulkaccountsessionsrevoke) | any key | Sign out one of your devices, for many at once |
| [`ride_options`](#ride_options) | [`POST /api/journey/options`](api.md#post-apijourneyoptions) | any key | Every way to ride one leg |
| [`routing_engine_test`](#routing_engine_test) | [`POST /api/providers/{engine}/test`](api.md#post-apiprovidersenginetest) | any key | Test a routing engine |
| [`routing_engines`](#routing_engines) | [`GET /api/providers`](api.md#get-apiproviders) | any key | Routing engines and your keys |
| [`search_places`](#search_places) | [`GET /api/places/search`](api.md#get-apiplacessearch) | any key | Search places |
| [`set_place_search`](#set_place_search) | [`POST /api/account/place-search`](api.md#post-apiaccountplace-search) | any key | Choose your place search service |
| [`set_shortcuts`](#set_shortcuts) | [`POST /api/account/shortcuts`](api.md#post-apiaccountshortcuts) | any key | Change your keyboard shortcuts |
| [`set_theme`](#set_theme) | [`POST /api/account/theme`](api.md#post-apiaccounttheme) | any key | Pick your theme |
| [`set_themes`](#set_themes) | [`POST /api/account/themes`](api.md#post-apiaccountthemes) | any key | Replace your own themes |
| [`sweep_journey`](#sweep_journey) | [`POST /api/journey/sweep`](api.md#post-apijourneysweep) | any key | Find the best time to go |
| [`trips_check`](#trips_check) | [`POST /api/trips/{trip_id}/check`](api.md#post-apitripstrip_idcheck) | any key | Check a saved trip now |
| [`trips_delete`](#trips_delete) | [`POST /api/trips/{trip_id}/delete`](api.md#post-apitripstrip_iddelete) | any key | Delete a saved trip |
| [`trips_delete_bulk`](#trips_delete_bulk) | [`POST /api/bulk/trips/delete`](api.md#post-apibulktripsdelete) | any key | Delete a saved trip, for many at once |
| [`trips_get`](#trips_get) | [`GET /api/trips/{trip_id}`](api.md#get-apitripstrip_id) | any key | Get a saved trip |
| [`trips_list`](#trips_list) | [`GET /api/trips`](api.md#get-apitrips) | any key | List your saved trips |
| [`trips_restore`](#trips_restore) | [`POST /api/trips/{trip_id}/restore`](api.md#post-apitripstrip_idrestore) | any key | Restore a deleted trip |
| [`trips_restore_bulk`](#trips_restore_bulk) | [`POST /api/bulk/trips/restore`](api.md#post-apibulktripsrestore) | any key | Restore a deleted trip, for many at once |
| [`trips_save`](#trips_save) | [`POST /api/trips`](api.md#post-apitrips) | any key | Save a trip |
| [`trips_unwatch`](#trips_unwatch) | [`POST /api/trips/{trip_id}/unwatch`](api.md#post-apitripstrip_idunwatch) | any key | Stop watching a saved trip |
| [`trips_update`](#trips_update) | [`POST /api/trips/{trip_id}/update`](api.md#post-apitripstrip_idupdate) | any key | Rename a trip or edit its notes |
| [`trips_watch`](#trips_watch) | [`POST /api/trips/{trip_id}/watch`](api.md#post-apitripstrip_idwatch) | any key | Watch a saved trip |
| [`watches_list`](#watches_list) | [`GET /api/watches`](api.md#get-apiwatches) | any key | List the trips you watch |
| [`ways_to_network`](#ways_to_network) | [`POST /api/journey/network`](api.md#post-apijourneynetwork) | any key | Ways onto the network |
| [`whoami`](#whoami) | [`GET /api/me`](api.md#get-apime) | any key | Who am I |

## admin_cancel_login_link

Void an account's live login link without making a new one: a link that went somewhere it should not have. Devices it already signed in stay signed in; admin_revoke_access ends those too. Answers with removed: 0 or 1.

|  |  |
|---|---|
| Route | [`POST /api/admin/users/{user_id}/cancel-login-link`](api.md#post-apiadminusersuser_idcancel-login-link) |
| Read only | no |
| Destructive | yes |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `user_id` | integer | yes | at least 1 | The account's id, from GET /api/admin/users (admin_list_users over MCP). |

## admin_cancel_login_link_bulk

Runs admin_cancel_login_link once per item: items holds each call's arguments, shared the arguments they have in common (an item's own win). In order; one failing does not stop the rest, and the reply says how each went. At most 100 items.

|  |  |
|---|---|
| Route | [`POST /api/bulk/admin/users/cancel-login-link`](api.md#post-apibulkadminuserscancel-login-link) |
| Read only | no |
| Destructive | yes |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `items` | array of object | yes |  | One entry per thing to change: its id, and any field that differs from shared. |
| `items[].user_id` | integer | yes | at least 1 | The account's id, from GET /api/admin/users (admin_list_users over MCP). |
| `shared` | object | no |  | Fields every item gets, unless the item sets its own. |

## admin_copy_user_data

Copies what from_user_id made in the app (its themes and shortcuts, its files, and the app's own records) to user_id, as new records, in one step: all of it or none. Sessions, API keys, login and invite links, webhooks, the password, the PIN and two-factor are never copied. Themes and shortcuts are copied only to an account with none of its own. 409 when either account is the owner, an owner seat or a service account; the owner rule applies to both accounts. dry_run says what would be copied and writes nothing.

|  |  |
|---|---|
| Route | [`POST /api/admin/users/{user_id}/copy-from`](api.md#post-apiadminusersuser_idcopy-from) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `dry_run` | boolean | no |  | Say what would be copied, and write nothing. |
| `from_user_id` | integer | yes | at least 1 | The account whose data is copied. user_id, in the path, receives the copy. |
| `on_name_clash` | string | no | one of `suffix`, `merge`, `skip` | A record whose name the target already has: suffix (the default) copies it with " (from <source's name>)" added; merge puts its items into the target's record of that name where the part supports it, and is suffix elsewhere; skip leaves it out. |
| `user_id` | integer | yes | at least 1 | The account's id, from GET /api/admin/users (admin_list_users over MCP). |

## admin_create_invite_link

One link for a group: each person who opens it joins as a new account with role (user, the default, or viewer), up to max_uses people, for days days. Answers with join_url (shown only now) and the link's details. Revoking or deleting this API key switches the link off.

|  |  |
|---|---|
| Route | [`POST /api/admin/invite-links`](api.md#post-apiadmininvite-links) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `days` | integer | yes | 1 to 365 |  |
| `label` | string | yes | 1 to 80 characters |  |
| `max_uses` | integer | yes | 1 to 1000 |  |
| `role` | string | no | one of `user`, `viewer`; default `user` | The role each person who joins gets: user, or viewer (reads only). |

## admin_create_mirror

Copies what from_user_id makes in the app to to_user_id, and keeps the copies current: new records, changes and deletes follow within about a minute. two_way mirrors to_user_id's back as well; when a record changed on both sides, the later change wins. Records that arrived through a mirror are never mirrored onward. The parts are copy-from's (themes and shortcuts are not mirrored); the refusals are copy-from's, plus 409 when the two accounts already have a mirror. The first sync runs now, and the reply carries its report.

|  |  |
|---|---|
| Route | [`POST /api/admin/mirrors`](api.md#post-apiadminmirrors) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `from_user_id` | integer | yes | at least 1 | The account whose data is mirrored. |
| `on_name_clash` | string | no | one of `suffix`, `merge`, `skip` | A record whose name the other account already has: suffix (the default) copies it with " (from <name>)" added; skip leaves it out. merge is suffix here. |
| `to_user_id` | integer | yes | at least 1 | The account that receives the copies. |
| `two_way` | boolean | no |  | Mirror to_user_id's data back to from_user_id too. When a record changed on both sides, the later change wins. |

## admin_create_user

Make a new account and its first login link, to hand to the person. role is admin, user or viewer (reads only). account_expires_at, when given, is when the account stops working. Answers with user_id and the link. Answers with login_url (open it to sign in; it works once unless max_uses says otherwise), expires_at and max_uses. Any older link the account could still use stops working; its signed-in devices stay signed in. Revoking or deleting this API key voids the link while it is unused, and signs out every device it signed in.

|  |  |
|---|---|
| Route | [`POST /api/admin/users`](api.md#post-apiadminusers) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `account_expires_at` | string (date-time) or null | no |  | When the account stops working (RFC 3339). Left out: never. expires_in_minutes is the login link's expiry, not this. |
| `display_name` | string | yes | 1 to 80 characters |  |
| `expires_in_minutes` | integer or null | no | 0 to 525600 | 0 never expires. Default auth.login_token_ttl_seconds for a link that works once, auth.multi_use_login_token_ttl_seconds otherwise. |
| `kind` | string | no | one of `person`, `service`; default `person` | person, the default. service is refused (403 service_account): a service account is made by Connect on the owner's API keys screen. |
| `max_uses` | integer or null | no | 0 to 1000 | Sign-ins the link allows: 1-1000, or 0 for unlimited. Default 1. |
| `role` | string | yes | one of `admin`, `user`, `viewer` |  |

## admin_create_view_link

A link that shows the account to whoever opens it, read-only, with no sign-in: what the person sees, minus their sign-in settings. It lasts 7 days and any number of visits unless you say otherwise. The owner rule applies; an owner seat and a service account have none. The path is shown only now.

|  |  |
|---|---|
| Route | [`POST /api/admin/users/{user_id}/view-links`](api.md#post-apiadminusersuser_idview-links) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `auto_open` | boolean | no |  | Open the view as soon as the link is visited, without the visitor pressing Open view. Needs max_uses 0 (unlimited). Default false. |
| `expires_in_minutes` | integer or null | no | 0 to 525600 | 0 never expires. Default 10080 (7 days). |
| `label` | string | no | at most 80 characters | What the link is for, shown in the list of links. At most 80 characters. |
| `max_uses` | integer or null | no | 0 to 1000 | Visits the link allows: 1-1000, or 0 (the default) for unlimited. |
| `show_banner` | boolean | no |  | Show the visitor a banner saying whose account this is, read-only, with a Stop viewing button. Default false: the view is read-only either way, with nothing saying so. |
| `user_id` | integer | yes | at least 1 | The account's id, from GET /api/admin/users (admin_list_users over MCP). |

## admin_delete_invite_link

Take an invite link off the list and stop it working. The accounts it made stay. admin_restore_invite_link undoes it for a few minutes.

|  |  |
|---|---|
| Route | [`POST /api/admin/invite-links/{link_id}/delete`](api.md#post-apiadmininvite-linkslink_iddelete) |
| Read only | no |
| Destructive | yes |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `link_id` | string | yes |  | The link's id, from GET /api/admin/invite-links (admin_list_invite_links over MCP). |

## admin_delete_invite_link_bulk

Runs admin_delete_invite_link once per item: items holds each call's arguments, shared the arguments they have in common (an item's own win). In order; one failing does not stop the rest, and the reply says how each went. At most 100 items.

|  |  |
|---|---|
| Route | [`POST /api/bulk/admin/invite-links/delete`](api.md#post-apibulkadmininvite-linksdelete) |
| Read only | no |
| Destructive | yes |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `items` | array of object | yes |  | One entry per thing to change: its id, and any field that differs from shared. |
| `items[].link_id` | string | yes |  | The link's id, from GET /api/admin/invite-links (admin_list_invite_links over MCP). |
| `shared` | object | no |  | Fields every item gets, unless the item sets its own. |

## admin_delete_mirror

The mirror stops. Its copies stay, as ordinary records of the account they are in, unless remove_copies is true.

|  |  |
|---|---|
| Route | [`POST /api/admin/mirrors/{mirror_id}/delete`](api.md#post-apiadminmirrorsmirror_iddelete) |
| Read only | no |
| Destructive | yes |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `mirror_id` | integer | yes | at least 1 | The mirror's id, from GET /api/admin/mirrors (admin_list_mirrors over MCP). |
| `remove_copies` | boolean | no |  | Delete the copies the mirror made too. Without it they stay, as ordinary records of the account they are in. |

## admin_delete_user

Remove an account for good, with its sessions, login link and API keys. Cannot be undone: admin_set_user_disabled is the reversible version. Only the owner deletes an admin; nobody deletes the owner or themselves.

|  |  |
|---|---|
| Route | [`POST /api/admin/users/{user_id}/delete`](api.md#post-apiadminusersuser_iddelete) |
| Read only | no |
| Destructive | yes |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `moved` | boolean | no |  | true once the account moved to another instance and the import there answered: each kind of record then removes here what the move took along (AUTH-89). |
| `user_id` | integer | yes | at least 1 | The account's id, from GET /api/admin/users (admin_list_users over MCP). |

## admin_delete_user_bulk

Runs admin_delete_user once per item: items holds each call's arguments, shared the arguments they have in common (an item's own win). In order; one failing does not stop the rest, and the reply says how each went. At most 100 items.

|  |  |
|---|---|
| Route | [`POST /api/bulk/admin/users/delete`](api.md#post-apibulkadminusersdelete) |
| Read only | no |
| Destructive | yes |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `items` | array of object | yes |  | One entry per thing to change: its id, and any field that differs from shared. |
| `items[].moved` | boolean | no |  | true once the account moved to another instance and the import there answered: each kind of record then removes here what the move took along (AUTH-89). |
| `items[].user_id` | integer | yes | at least 1 | The account's id, from GET /api/admin/users (admin_list_users over MCP). |
| `shared` | object | no |  | Fields every item gets, unless the item sets its own. |
| `shared.moved` | boolean | no |  | true once the account moved to another instance and the import there answered: each kind of record then removes here what the move took along (AUTH-89). |

## admin_fares_delete

Drops the shared fares for one country, so the defaults apply again to everyone without their own. 404 when there were none. admin_fares_set puts them back.

|  |  |
|---|---|
| Route | [`POST /api/admin/fares/{country}/delete`](api.md#post-apiadminfarescountrydelete) |
| Read only | no |
| Destructive | yes |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `country` | string | yes |  | ISO 3166 alpha-2 country code, such as TH. |

## admin_fares_list

The countries whose fares an admin replaced for everyone in the instance, a page at a time, by country code.

|  |  |
|---|---|
| Route | [`GET /api/admin/fares`](api.md#get-apiadminfares) |
| Read only | yes |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `limit` | integer | no | 1 to 1000; default `200` | Rows to return. Default 200. |
| `offset` | integer | no | at least 0 | Rows to skip: the next value of the previous page. |

## admin_fares_set

Replaces the fares everyone in the instance gets for one country (a person's own fares still win, per mode). Whatever was shared for that country is replaced as a whole.

|  |  |
|---|---|
| Route | [`POST /api/admin/fares/{country}/set`](api.md#post-apiadminfarescountryset) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `country` | string | yes |  | ISO 3166 alpha-2 country code, such as TH. |
| `currency` | string | yes |  | ISO 4217 code the amounts are in. |
| `rates` | map of object | yes |  | The modes to replace; any left out keep the default (or the shared fare). |

## admin_get_theme_defaults

The theme list everyone without their own list sees. themes is null while the built-in ones apply.

|  |  |
|---|---|
| Route | [`GET /api/admin/theme-defaults`](api.md#get-apiadmintheme-defaults) |
| Read only | yes |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|

## admin_list_files

Every account's files, a page at a time, with whose each one is (user_id, user_name). next is the offset of the following page, or null on the last one.

|  |  |
|---|---|
| Route | [`GET /api/admin/files`](api.md#get-apiadminfiles) |
| Read only | yes |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `dir` | string | no | one of `asc`, `desc` | Default asc. |
| `limit` | integer | no | 1 to 1000; default `200` | Rows to return. Default 200. |
| `offset` | integer | no | at least 0 | Rows to skip: the next value of the previous page. |
| `q` | string | no |  | Keep files whose name or owner contains this, in any case. |
| `sort` | string | no | one of `name`, `user_name`, `size`, `created_at` | Field to sort the whole list by. Rows without it go last. |

## admin_list_invite_links

Group invite links, a page at a time: label, places used and left, expiry, and whether each still works. The links themselves are never shown again after creation. next is the offset of the following page, or null on the last one.

|  |  |
|---|---|
| Route | [`GET /api/admin/invite-links`](api.md#get-apiadmininvite-links) |
| Read only | yes |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `dir` | string | no | one of `asc`, `desc` | Default asc. |
| `limit` | integer | no | 1 to 1000; default `200` | Rows to return. Default 200. |
| `offset` | integer | no | at least 0 | Rows to skip: the next value of the previous page. |
| `q` | string | no |  | Keep links whose label or maker contains this, in any case. |
| `sort` | string | no | one of `label`, `used`, `expires_at` | Field to sort the whole list by. Rows without it go last. |

## admin_list_mirrors

Every mirror, or with user_id only those that account is on, with each one's last sync, its report and any error.

|  |  |
|---|---|
| Route | [`GET /api/admin/mirrors`](api.md#get-apiadminmirrors) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `user_id` | integer | no | at least 0 | Only the mirrors this account is on, either side. |

## admin_list_user_sessions

Where an account is signed in: every session, with when it started and was last seen. Addresses are shown to the owner and service accounts only. Nobody sees the owner's, and only the owner sees another admin's.

|  |  |
|---|---|
| Route | [`GET /api/admin/users/{user_id}/sessions`](api.md#get-apiadminusersuser_idsessions) |
| Read only | yes |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `limit` | integer | no | 1 to 1000; default `200` | Rows to return. Default 200. |
| `offset` | integer | no | at least 0 | Rows to skip: the next value of the previous page. |
| `user_id` | integer | yes | at least 1 | The account's id, from GET /api/admin/users (admin_list_users over MCP). |

## admin_list_users

Accounts, a page at a time, including disabled ones, with each one's role and which is the owner. next is the offset of the following page, or null on the last one.

|  |  |
|---|---|
| Route | [`GET /api/admin/users`](api.md#get-apiadminusers) |
| Read only | yes |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `dir` | string | no | one of `asc`, `desc` | Default asc. |
| `limit` | integer | no | 1 to 1000; default `200` | Rows to return. Default 200. |
| `offset` | integer | no | at least 0 | Rows to skip: the next value of the previous page. |
| `q` | string | no |  | Keep accounts whose name or username contains this, in any case. |
| `sort` | string | no | one of `display_name`, `role`, `disabled`, `created_at` | Field to sort the whole list by. Rows without it go last. |

## admin_list_view_links

The account's view links, newest first, with what each allows and whether it still opens the account. Revoked and expired ones stay listed for 30 days.

|  |  |
|---|---|
| Route | [`GET /api/admin/users/{user_id}/view-links`](api.md#get-apiadminusersuser_idview-links) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `user_id` | integer | yes | at least 1 | The account's id, from GET /api/admin/users (admin_list_users over MCP). |

## admin_reissue_login

For someone who lost their device or their link: a fresh login link for their account. Answers with login_url (open it to sign in; it works once unless max_uses says otherwise), expires_at and max_uses. Any older link the account could still use stops working; its signed-in devices stay signed in. Revoking or deleting this API key voids the link while it is unused, and signs out every device it signed in.

|  |  |
|---|---|
| Route | [`POST /api/admin/users/{user_id}/reissue-login`](api.md#post-apiadminusersuser_idreissue-login) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `expires_in_minutes` | integer or null | no | 0 to 525600 | 0 never expires. Default auth.login_token_ttl_seconds for a link that works once, auth.multi_use_login_token_ttl_seconds otherwise. |
| `max_uses` | integer or null | no | 0 to 1000 | Sign-ins the link allows: 1-1000, or 0 for unlimited. Default 1. |
| `user_id` | integer | yes | at least 1 | The account's id, from GET /api/admin/users (admin_list_users over MCP). |

## admin_rename_invite_link

Change the label people see on an invite link's join page (1-80 characters). expect, when given, is the label you think it has now.

|  |  |
|---|---|
| Route | [`POST /api/admin/invite-links/{link_id}/rename`](api.md#post-apiadmininvite-linkslink_idrename) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `expect` | string or null | no |  | The label you think it has. Answers 409 if it has another. |
| `label` | string | yes | 1 to 80 characters | 1-80 characters. |
| `link_id` | string | yes |  | The link's id, from GET /api/admin/invite-links (admin_list_invite_links over MCP). |

## admin_rename_user

Change another account's display name (1-80 characters). Only the owner, or an instance admin, renames an admin. expect, when given, is the name you think it has now; if it changed meanwhile the rename is refused with the current name.

|  |  |
|---|---|
| Route | [`POST /api/admin/users/{user_id}/rename`](api.md#post-apiadminusersuser_idrename) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `display_name` | string | yes | 1 to 80 characters | 1-80 characters. |
| `expect` | string or null | no |  | The name you think they have. Answers 409 if it is another. |
| `user_id` | integer | yes | at least 1 | The account's id, from GET /api/admin/users (admin_list_users over MCP). |

## admin_reset_two_factor

For someone who lost both their phone and their recovery codes: switches their two-factor sign-in off so a login link lets them in again. Only the owner resets an admin's; the owner's is reset from a shell.

|  |  |
|---|---|
| Route | [`POST /api/admin/users/{user_id}/reset-two-factor`](api.md#post-apiadminusersuser_idreset-two-factor) |
| Read only | no |
| Destructive | yes |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `user_id` | integer | yes | at least 1 | The account's id, from GET /api/admin/users (admin_list_users over MCP). |

## admin_reset_two_factor_bulk

Runs admin_reset_two_factor once per item: items holds each call's arguments, shared the arguments they have in common (an item's own win). In order; one failing does not stop the rest, and the reply says how each went. At most 100 items.

|  |  |
|---|---|
| Route | [`POST /api/bulk/admin/users/reset-two-factor`](api.md#post-apibulkadminusersreset-two-factor) |
| Read only | no |
| Destructive | yes |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `items` | array of object | yes |  | One entry per thing to change: its id, and any field that differs from shared. |
| `items[].user_id` | integer | yes | at least 1 | The account's id, from GET /api/admin/users (admin_list_users over MCP). |
| `shared` | object | no |  | Fields every item gets, unless the item sets its own. |

## admin_restore_invite_link

Bring back an invite link deleted in the last few minutes, working as before. The link then counts as this key's: revoking the key switches it off.

|  |  |
|---|---|
| Route | [`POST /api/admin/invite-links/{link_id}/restore`](api.md#post-apiadmininvite-linkslink_idrestore) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `link_id` | string | yes |  | The link's id, from GET /api/admin/invite-links (admin_list_invite_links over MCP). |

## admin_restore_invite_link_bulk

Runs admin_restore_invite_link once per item: items holds each call's arguments, shared the arguments they have in common (an item's own win). In order; one failing does not stop the rest, and the reply says how each went. At most 100 items.

|  |  |
|---|---|
| Route | [`POST /api/bulk/admin/invite-links/restore`](api.md#post-apibulkadmininvite-linksrestore) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `items` | array of object | yes |  | One entry per thing to change: its id, and any field that differs from shared. |
| `items[].link_id` | string | yes |  | The link's id, from GET /api/admin/invite-links (admin_list_invite_links over MCP). |
| `shared` | object | no |  | Fields every item gets, unless the item sets its own. |

## admin_revoke_access

For an account that may be compromised: ends every session and voids its live login link and every API key it holds, at once. The account stays enabled; admin_reissue_login lets its owner back in. The owner and your own account cannot be revoked.

|  |  |
|---|---|
| Route | [`POST /api/admin/users/{user_id}/revoke-access`](api.md#post-apiadminusersuser_idrevoke-access) |
| Read only | no |
| Destructive | yes |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `user_id` | integer | yes | at least 1 | The account's id, from GET /api/admin/users (admin_list_users over MCP). |

## admin_revoke_access_bulk

Runs admin_revoke_access once per item: items holds each call's arguments, shared the arguments they have in common (an item's own win). In order; one failing does not stop the rest, and the reply says how each went. At most 100 items.

|  |  |
|---|---|
| Route | [`POST /api/bulk/admin/users/revoke-access`](api.md#post-apibulkadminusersrevoke-access) |
| Read only | no |
| Destructive | yes |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `items` | array of object | yes |  | One entry per thing to change: its id, and any field that differs from shared. |
| `items[].user_id` | integer | yes | at least 1 | The account's id, from GET /api/admin/users (admin_list_users over MCP). |
| `shared` | object | no |  | Fields every item gets, unless the item sets its own. |

## admin_revoke_invite_link

Stop an invite link from letting anyone else join or sign in through it. Accounts it already made keep working. Cannot be switched back on.

|  |  |
|---|---|
| Route | [`POST /api/admin/invite-links/{link_id}/revoke`](api.md#post-apiadmininvite-linkslink_idrevoke) |
| Read only | no |
| Destructive | yes |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `link_id` | string | yes |  | The link's id, from GET /api/admin/invite-links (admin_list_invite_links over MCP). |

## admin_revoke_invite_link_bulk

Runs admin_revoke_invite_link once per item: items holds each call's arguments, shared the arguments they have in common (an item's own win). In order; one failing does not stop the rest, and the reply says how each went. At most 100 items.

|  |  |
|---|---|
| Route | [`POST /api/bulk/admin/invite-links/revoke`](api.md#post-apibulkadmininvite-linksrevoke) |
| Read only | no |
| Destructive | yes |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `items` | array of object | yes |  | One entry per thing to change: its id, and any field that differs from shared. |
| `items[].link_id` | string | yes |  | The link's id, from GET /api/admin/invite-links (admin_list_invite_links over MCP). |
| `shared` | object | no |  | Fields every item gets, unless the item sets its own. |

## admin_revoke_user_session

End one of an account's sessions, rather than all of them with admin_revoke_access.

|  |  |
|---|---|
| Route | [`POST /api/admin/users/{user_id}/sessions/{session_id}/revoke`](api.md#post-apiadminusersuser_idsessionssession_idrevoke) |
| Read only | no |
| Destructive | yes |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `session_id` | string | yes |  | The device's id, from GET /api/account/sessions or GET /api/admin/users/{user_id}/sessions (list_my_sessions or admin_list_user_sessions over MCP). |
| `user_id` | integer | yes | at least 1 | The account's id, from GET /api/admin/users (admin_list_users over MCP). |

## admin_revoke_user_session_bulk

Runs admin_revoke_user_session once per item: items holds each call's arguments, shared the arguments they have in common (an item's own win). In order; one failing does not stop the rest, and the reply says how each went. At most 100 items.

|  |  |
|---|---|
| Route | [`POST /api/bulk/admin/users/sessions/revoke`](api.md#post-apibulkadminuserssessionsrevoke) |
| Read only | no |
| Destructive | yes |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `items` | array of object | yes |  | One entry per thing to change: its id, and any field that differs from shared. |
| `items[].session_id` | string | yes |  | The device's id, from GET /api/account/sessions or GET /api/admin/users/{user_id}/sessions (list_my_sessions or admin_list_user_sessions over MCP). |
| `items[].user_id` | integer | yes | at least 1 | The account's id, from GET /api/admin/users (admin_list_users over MCP). |
| `shared` | object | no |  | Fields every item gets, unless the item sets its own. |

## admin_revoke_view_link

The link stops working, and every view it has open ends. The owner rule applies.

|  |  |
|---|---|
| Route | [`POST /api/admin/users/{user_id}/view-links/{link_id}/revoke`](api.md#post-apiadminusersuser_idview-linkslink_idrevoke) |
| Read only | no |
| Destructive | yes |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `link_id` | string | yes | 1 to 64 characters | The link's id, from the list of the account's view links. |
| `user_id` | integer | yes | at least 1 | The account's id, from GET /api/admin/users (admin_list_users over MCP). |

## admin_set_invite_link_limits

Set how many people the link may take in (never fewer than have joined) and, when days is given, a new expiry counted from now. The link then counts as this key's: revoking the key switches it off.

|  |  |
|---|---|
| Route | [`POST /api/admin/invite-links/{link_id}/limits`](api.md#post-apiadmininvite-linkslink_idlimits) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `days` | integer or null | no | 1 to 365 | Counted from now. Leave out to keep the expiry. |
| `link_id` | string | yes |  | The link's id, from GET /api/admin/invite-links (admin_list_invite_links over MCP). |
| `max_uses` | integer | yes | 1 to 1000 | Not fewer than have joined. |

## admin_set_theme_defaults

Replace the theme list everyone without their own list sees, 1 to 40 themes in the Theme schema of the API reference. null puts the built-in themes back.

|  |  |
|---|---|
| Route | [`POST /api/admin/theme-defaults`](api.md#post-apiadmintheme-defaults) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `builtins` | integer | no |  | Which built-in themes this list has seen: the highest since in Theme.builtIn (static/js/theme.js) when it was saved. Built-in themes added after that join the list the browser shows. Left out: 0, the first ones. |
| `themes` | array of object or null | no |  | 1 to 40 themes. null goes back to the built-in ones. |
| `themes[].accent` | string | yes |  | The main color: what you can press. |
| `themes[].background` | string | no |  | The page. Left out: the mode's own. |
| `themes[].button` | object or null | no |  | How the theme's buttons look. A choice left out is the default (rounded, normal, raised, normal). |
| `themes[].button.case` | string | no | one of `normal`, `upper` |  |
| `themes[].button.depth` | string | no | one of `flat`, `raised`, `glossy` |  |
| `themes[].button.shape` | string | no | one of `square`, `soft`, `rounded`, `pill` |  |
| `themes[].button.weight` | string | no | one of `normal`, `medium`, `bold` |  |
| `themes[].dark` | object or null | no |  | A light theme's colors for dark mode, kept while it is light. Switching the theme to dark swaps them in. A light theme's light (or a dark theme's dark) is dropped. |
| `themes[].dark.accent` | string | yes |  | The main color: what you can press. |
| `themes[].dark.background` | string | no |  | The page. Left out: the mode's own. |
| `themes[].dark.overrides` | map of string | no |  | Worked-out colors replaced by name: text, accent, accentFg, accentText, second, secondFg, secondText, link, navLink, background, surface, nested, chrome, bar (the bar across the top), barText, info, infoBorder, border, rowOdd and rowEven (alternating table rows), and for each button variant V (Secondary, Success, Danger, Warning, Info, Light, Dark) btnV, btnVFg and btnVText. Leaving one out puts the readable color back. |
| `themes[].dark.second` | string | yes |  | Says where you are: active nav item, headings, info. |
| `themes[].dark.surface` | string | no |  | Cards. Left out: the mode's own. |
| `themes[].id` | string | yes |  | Lower-case letters, digits, - and _, up to 32. |
| `themes[].light` | object or null | no |  | A dark theme's colors for light mode, kept while it is dark. Switching the theme to light swaps them in. |
| `themes[].light.accent` | string | yes |  | The main color: what you can press. |
| `themes[].light.background` | string | no |  | The page. Left out: the mode's own. |
| `themes[].light.overrides` | map of string | no |  | Worked-out colors replaced by name: text, accent, accentFg, accentText, second, secondFg, secondText, link, navLink, background, surface, nested, chrome, bar (the bar across the top), barText, info, infoBorder, border, rowOdd and rowEven (alternating table rows), and for each button variant V (Secondary, Success, Danger, Warning, Info, Light, Dark) btnV, btnVFg and btnVText. Leaving one out puts the readable color back. |
| `themes[].light.second` | string | yes |  | Says where you are: active nav item, headings, info. |
| `themes[].light.surface` | string | no |  | Cards. Left out: the mode's own. |
| `themes[].mode` | string | yes | one of `light`, `dark` |  |
| `themes[].name` | string | yes |  | 1 to 60 characters. |
| `themes[].overrides` | map of string | no |  | Worked-out colors replaced by name: text, accent, accentFg, accentText, second, secondFg, secondText, link, navLink, background, surface, nested, chrome, bar (the bar across the top), barText, info, infoBorder, border, rowOdd and rowEven (alternating table rows), and for each button variant V (Secondary, Success, Danger, Warning, Info, Light, Dark) btnV, btnVFg and btnVText. Leaving one out puts the readable color back. |
| `themes[].second` | string | yes |  | Says where you are: active nav item, headings, info. |
| `themes[].surface` | string | no |  | Cards. Left out: the mode's own. |

## admin_set_user_disabled

Switch an account off (disabled: true) or back on (false). Disabling signs it out everywhere and voids its live login link; its API keys stop working while it is off. Reversible. The owner and your own account cannot be disabled.

|  |  |
|---|---|
| Route | [`POST /api/admin/users/{user_id}/disabled`](api.md#post-apiadminusersuser_iddisabled) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `disabled` | boolean | yes |  |  |
| `user_id` | integer | yes | at least 1 | The account's id, from GET /api/admin/users (admin_list_users over MCP). |

## admin_set_user_disabled_bulk

Runs admin_set_user_disabled once per item: items holds each call's arguments, shared the arguments they have in common (an item's own win). In order; one failing does not stop the rest, and the reply says how each went. At most 100 items.

|  |  |
|---|---|
| Route | [`POST /api/bulk/admin/users/disabled`](api.md#post-apibulkadminusersdisabled) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `items` | array of object | yes |  | One entry per thing to change: its id, and any field that differs from shared. |
| `items[].disabled` | boolean | no |  |  |
| `items[].user_id` | integer | yes | at least 1 | The account's id, from GET /api/admin/users (admin_list_users over MCP). |
| `shared` | object | no |  | Fields every item gets, unless the item sets its own. |
| `shared.disabled` | boolean | no |  |  |

## admin_set_user_expiry

expires_at is when the account stops working (RFC 3339), or null for never. Once it passes the account counts as disabled: sign-in, its sessions and its keys stop, and housekeeping disables it and revokes its access. A later expiry does not re-enable an account housekeeping already disabled. It must be in the future. The owner's account never expires, nobody sets their own, and only the owner sets an admin's.

|  |  |
|---|---|
| Route | [`POST /api/admin/users/{user_id}/expiry`](api.md#post-apiadminusersuser_idexpiry) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `expires_at` | string (date-time) or null | yes |  | When the account stops working (RFC 3339), or null for never. |
| `user_id` | integer | yes | at least 1 | The account's id, from GET /api/admin/users (admin_list_users over MCP). |

## admin_set_user_role

Make an account an admin, an ordinary user, or a viewer, who may read but change nothing. Only the owner takes an admin's rights away; the owner is always an admin, and nobody changes their own role. Becoming an admin ends the account's sessions and live login link. Inside an instance, only the owner makes or unmakes an instance_admin, and an instance_admin may take an admin's rights away.

|  |  |
|---|---|
| Route | [`POST /api/admin/users/{user_id}/role`](api.md#post-apiadminusersuser_idrole) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `role` | string | yes | one of `instance_admin`, `admin`, `user`, `viewer` |  |
| `user_id` | integer | yes | at least 1 | The account's id, from GET /api/admin/users (admin_list_users over MCP). |

## admin_set_user_role_bulk

Runs admin_set_user_role once per item: items holds each call's arguments, shared the arguments they have in common (an item's own win). In order; one failing does not stop the rest, and the reply says how each went. At most 100 items.

|  |  |
|---|---|
| Route | [`POST /api/bulk/admin/users/role`](api.md#post-apibulkadminusersrole) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `items` | array of object | yes |  | One entry per thing to change: its id, and any field that differs from shared. |
| `items[].role` | string | no | one of `instance_admin`, `admin`, `user`, `viewer` |  |
| `items[].user_id` | integer | yes | at least 1 | The account's id, from GET /api/admin/users (admin_list_users over MCP). |
| `shared` | object | no |  | Fields every item gets, unless the item sets its own. |
| `shared.role` | string | no | one of `instance_admin`, `admin`, `user`, `viewer` |  |

## admin_set_user_theme

Put one theme (the Theme schema) on another account and make it the one it uses. It starts from the list the account sees now (its own, else the defaults, else the built-in ones), replaces the theme with the same id or adds it at the end (at most 40), and saves that as the account's own list. Only the owner does this to an admin, and nobody to the owner.

|  |  |
|---|---|
| Route | [`POST /api/admin/users/{user_id}/theme`](api.md#post-apiadminusersuser_idtheme) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `theme` | object | yes |  | The theme to put on the account and make its pick, in the Theme schema. One with the same id replaces it. |
| `theme.accent` | string | yes |  | The main color: what you can press. |
| `theme.background` | string | no |  | The page. Left out: the mode's own. |
| `theme.button` | object or null | no |  | How the theme's buttons look. A choice left out is the default (rounded, normal, raised, normal). |
| `theme.button.case` | string | no | one of `normal`, `upper` |  |
| `theme.button.depth` | string | no | one of `flat`, `raised`, `glossy` |  |
| `theme.button.shape` | string | no | one of `square`, `soft`, `rounded`, `pill` |  |
| `theme.button.weight` | string | no | one of `normal`, `medium`, `bold` |  |
| `theme.dark` | object or null | no |  | A light theme's colors for dark mode, kept while it is light. Switching the theme to dark swaps them in. A light theme's light (or a dark theme's dark) is dropped. |
| `theme.dark.accent` | string | yes |  | The main color: what you can press. |
| `theme.dark.background` | string | no |  | The page. Left out: the mode's own. |
| `theme.dark.overrides` | map of string | no |  | Worked-out colors replaced by name: text, accent, accentFg, accentText, second, secondFg, secondText, link, navLink, background, surface, nested, chrome, bar (the bar across the top), barText, info, infoBorder, border, rowOdd and rowEven (alternating table rows), and for each button variant V (Secondary, Success, Danger, Warning, Info, Light, Dark) btnV, btnVFg and btnVText. Leaving one out puts the readable color back. |
| `theme.dark.second` | string | yes |  | Says where you are: active nav item, headings, info. |
| `theme.dark.surface` | string | no |  | Cards. Left out: the mode's own. |
| `theme.id` | string | yes |  | Lower-case letters, digits, - and _, up to 32. |
| `theme.light` | object or null | no |  | A dark theme's colors for light mode, kept while it is dark. Switching the theme to light swaps them in. |
| `theme.light.accent` | string | yes |  | The main color: what you can press. |
| `theme.light.background` | string | no |  | The page. Left out: the mode's own. |
| `theme.light.overrides` | map of string | no |  | Worked-out colors replaced by name: text, accent, accentFg, accentText, second, secondFg, secondText, link, navLink, background, surface, nested, chrome, bar (the bar across the top), barText, info, infoBorder, border, rowOdd and rowEven (alternating table rows), and for each button variant V (Secondary, Success, Danger, Warning, Info, Light, Dark) btnV, btnVFg and btnVText. Leaving one out puts the readable color back. |
| `theme.light.second` | string | yes |  | Says where you are: active nav item, headings, info. |
| `theme.light.surface` | string | no |  | Cards. Left out: the mode's own. |
| `theme.mode` | string | yes | one of `light`, `dark` |  |
| `theme.name` | string | yes |  | 1 to 60 characters. |
| `theme.overrides` | map of string | no |  | Worked-out colors replaced by name: text, accent, accentFg, accentText, second, secondFg, secondText, link, navLink, background, surface, nested, chrome, bar (the bar across the top), barText, info, infoBorder, border, rowOdd and rowEven (alternating table rows), and for each button variant V (Secondary, Success, Danger, Warning, Info, Light, Dark) btnV, btnVFg and btnVText. Leaving one out puts the readable color back. |
| `theme.second` | string | yes |  | Says where you are: active nav item, headings, info. |
| `theme.surface` | string | no |  | Cards. Left out: the mode's own. |
| `user_id` | integer | yes | at least 1 | The account's id, from GET /api/admin/users (admin_list_users over MCP). |

## admin_storage

How many bytes everyone's files use together, and this instance's storage limit (0 for none).

|  |  |
|---|---|
| Route | [`GET /api/admin/storage`](api.md#get-apiadminstorage) |
| Read only | yes |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|

## admin_switch_on_invite_link

Undo admin_revoke_invite_link: anyone still holding the link can use it again. The link then counts as this key's: revoking the key switches it off.

|  |  |
|---|---|
| Route | [`POST /api/admin/invite-links/{link_id}/switch-on`](api.md#post-apiadmininvite-linkslink_idswitch-on) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `link_id` | string | yes |  | The link's id, from GET /api/admin/invite-links (admin_list_invite_links over MCP). |

## admin_switch_on_invite_link_bulk

Runs admin_switch_on_invite_link once per item: items holds each call's arguments, shared the arguments they have in common (an item's own win). In order; one failing does not stop the rest, and the reply says how each went. At most 100 items.

|  |  |
|---|---|
| Route | [`POST /api/bulk/admin/invite-links/switch-on`](api.md#post-apibulkadmininvite-linksswitch-on) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `items` | array of object | yes |  | One entry per thing to change: its id, and any field that differs from shared. |
| `items[].link_id` | string | yes |  | The link's id, from GET /api/admin/invite-links (admin_list_invite_links over MCP). |
| `shared` | object | no |  | Fields every item gets, unless the item sets its own. |

## admin_sync_mirror

Runs the mirror's sync now and answers with it; the sync also runs on its own every 30 seconds or so.

|  |  |
|---|---|
| Route | [`POST /api/admin/mirrors/{mirror_id}/sync`](api.md#post-apiadminmirrorsmirror_idsync) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `mirror_id` | integer | yes | at least 1 | The mirror's id, from GET /api/admin/mirrors (admin_list_mirrors over MCP). |

## cancel_my_login_link

Void your account's live login link without making a new one. Devices it already signed in stay signed in. Answers with removed: 0 or 1.

|  |  |
|---|---|
| Route | [`POST /api/account/login-link/cancel`](api.md#post-apiaccountlogin-linkcancel) |
| Read only | no |
| Destructive | yes |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|

## create_my_login_link

A link that signs your own account in on a browser or another device. An API key may ask only if your account let it, from a browser session (POST /api/keys/{key_id}/sign-in); its link works once, for at most 15 minutes. Only works if this key was allowed to make sign-in links, on the API keys card. Answers with login_url (open it to sign in; it works once, for at most 15 minutes), expires_at and max_uses. Any older link the account could still use stops working; its signed-in devices stay signed in. Revoking or deleting this API key voids the link while it is unused, and signs out every device it signed in.

|  |  |
|---|---|
| Route | [`POST /api/account/login-link`](api.md#post-apiaccountlogin-link) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `expires_in_minutes` | integer or null | no | 0 to 525600 | 0 never expires. Default auth.login_token_ttl_seconds for a link that works once, auth.multi_use_login_token_ttl_seconds otherwise. |
| `max_uses` | integer or null | no | 0 to 1000 | Sign-ins the link allows: 1-1000, or 0 for unlimited. Default 1. |

## fares_countries

The countries that have a default fare table of their own, by code, with their currency. Any other country gets its price tier's table in US dollars (fares_defaults tells which).

|  |  |
|---|---|
| Route | [`GET /api/fares/countries`](api.md#get-apifarescountries) |
| Read only | yes |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `limit` | integer | no | 1 to 1000; default `200` | Rows to return. Default 200. |
| `offset` | integer | no | at least 0 | Rows to skip: the next value of the previous page. |

## fares_defaults

The fares the planner assumes in a country before anyone replaces them (currency and a rate per mode), with the shared fares an admin set for it and your own, when there are any.

|  |  |
|---|---|
| Route | [`GET /api/fares/defaults`](api.md#get-apifaresdefaults) |
| Read only | yes |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `country` | string | no |  | ISO 3166 alpha-2 country code, such as TH. Required. |

## fares_delete

Drops your fares for one country, so the shared fares and the defaults apply again. 404 when you had none. fares_set puts them back.

|  |  |
|---|---|
| Route | [`POST /api/fares/{country}/delete`](api.md#post-apifarescountrydelete) |
| Read only | no |
| Destructive | yes |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `country` | string | yes |  | ISO 3166 alpha-2 country code, such as TH. |

## fares_list

The countries whose fares you replaced, a page at a time, by country code. next is the offset of the following page, or null on the last one.

|  |  |
|---|---|
| Route | [`GET /api/fares`](api.md#get-apifares) |
| Read only | yes |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `limit` | integer | no | 1 to 1000; default `200` | Rows to return. Default 200. |
| `offset` | integer | no | at least 0 | Rows to skip: the next value of the previous page. |

## fares_set

Replaces your fares for one country: a currency and a rate for each mode you give (base, per_km, per_min, minimum, all in that currency). Modes you leave out keep the shared fare or the default. Whatever you had set for that country is replaced as a whole.

|  |  |
|---|---|
| Route | [`POST /api/fares/{country}/set`](api.md#post-apifarescountryset) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `country` | string | yes |  | ISO 3166 alpha-2 country code, such as TH. |
| `currency` | string | yes |  | ISO 4217 code the amounts are in. |
| `rates` | map of object | yes |  | The modes to replace; any left out keep the default (or the shared fare). |

## files_delete

Move one of your files to the bin. It can be restored for ten minutes; after that it is gone. files_restore brings it back.

|  |  |
|---|---|
| Route | [`POST /api/files/{file_id}/delete`](api.md#post-apifilesfile_iddelete) |
| Read only | no |
| Destructive | yes |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `file_id` | string | yes |  | The file's id, from GET /api/files (files_list over MCP). |

## files_delete_bulk

Runs files_delete once per item: items holds each call's arguments, shared the arguments they have in common (an item's own win). In order; one failing does not stop the rest, and the reply says how each went. At most 100 items.

|  |  |
|---|---|
| Route | [`POST /api/bulk/files/delete`](api.md#post-apibulkfilesdelete) |
| Read only | no |
| Destructive | yes |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `items` | array of object | yes |  | One entry per thing to change: its id, and any field that differs from shared. |
| `items[].file_id` | string | yes |  | The file's id, from GET /api/files (files_list over MCP). |
| `shared` | object | no |  | Fields every item gets, unless the item sets its own. |

## files_download_url

The address of one of your files. GET it over HTTP with the same Authorization: Bearer header this MCP connection uses; the bytes do not come through MCP.

|  |  |
|---|---|
| Route | [`GET /api/files/{file_id}/download`](api.md#get-apifilesfile_iddownload) |
| Read only | yes |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `file_id` | string | yes |  | The file's id, from GET /api/files (files_list over MCP). |

## files_finish_upload

Seal an upload once every piece has arrived; the file is then ready to download. Asked again, it answers the same. If pieces are missing it says how many arrived (received).

|  |  |
|---|---|
| Route | [`POST /api/files/{file_id}/finish`](api.md#post-apifilesfile_idfinish) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `file_id` | string | yes |  | The file's id, from GET /api/files (files_list over MCP). |

## files_get

One file: its details, and for an unfinished upload how many pieces have arrived (received), which is where to resume.

|  |  |
|---|---|
| Route | [`GET /api/files/{file_id}`](api.md#get-apifilesfile_id) |
| Read only | yes |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `file_id` | string | yes |  | The file's id, from GET /api/files (files_list over MCP). |

## files_list

Your uploaded files, a page at a time: id, name, type, size, state (always ready: a file still uploading is not listed) and when. next is the offset of the following page, or null on the last one.

|  |  |
|---|---|
| Route | [`GET /api/files`](api.md#get-apifiles) |
| Read only | yes |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `dir` | string | no | one of `asc`, `desc` | Default asc. |
| `limit` | integer | no | 1 to 1000; default `200` | Rows to return. Default 200. |
| `offset` | integer | no | at least 0 | Rows to skip: the next value of the previous page. |
| `q` | string | no |  | Keep files whose name contains this, in any case. |
| `sort` | string | no | one of `name`, `size`, `created_at` | Field to sort the whole list by. Rows without it go last. |

## files_rename

Give one of your files a new name. expect, when given, is the name you think it has now; a rename made meanwhile is refused with the current name.

|  |  |
|---|---|
| Route | [`POST /api/files/{file_id}/rename`](api.md#post-apifilesfile_idrename) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `expect` | string or null | no |  | The name you think it has. Answers 409 if it has another. |
| `file_id` | string | yes |  | The file's id, from GET /api/files (files_list over MCP). |
| `name` | string | yes |  | Cleaned like an upload's name. 1-255 bytes. |

## files_restore

Bring back a file you deleted, while it is still in the bin and your storage quota has room.

|  |  |
|---|---|
| Route | [`POST /api/files/{file_id}/restore`](api.md#post-apifilesfile_idrestore) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `file_id` | string | yes |  | The file's id, from GET /api/files (files_list over MCP). |

## files_restore_bulk

Runs files_restore once per item: items holds each call's arguments, shared the arguments they have in common (an item's own win). In order; one failing does not stop the rest, and the reply says how each went. At most 100 items.

|  |  |
|---|---|
| Route | [`POST /api/bulk/files/restore`](api.md#post-apibulkfilesrestore) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `items` | array of object | yes |  | One entry per thing to change: its id, and any field that differs from shared. |
| `items[].file_id` | string | yes |  | The file's id, from GET /api/files (files_list over MCP). |
| `shared` | object | no |  | Fields every item gets, unless the item sets its own. |

## files_start_upload

Reserve room for a file and get where to send it. The bytes do not go through MCP: POST each piece of chunk_bytes bytes (the last may be shorter), in order from index 0, as the raw body (Content-Type: application/octet-stream) to chunk_url with {index} filled in and the same Authorization: Bearer header this MCP connection uses. curl is a shell recipe that does all of it. Then call files_finish_upload.

|  |  |
|---|---|
| Route | [`POST /api/files`](api.md#post-apifiles) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `name` | string | yes |  |  |
| `size` | integer | yes | at least 0 |  |
| `type` | string | no |  | Shown in the list. Downloads are always application/octet-stream. |

## get_place_search

Whether your place searches ask Google or OpenStreetMap.

|  |  |
|---|---|
| Route | [`GET /api/account/place-search`](api.md#get-apiaccountplace-search) |
| Read only | yes |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|

## label_my_session

Give one of your devices a name (at most 80 characters; empty clears it). expect, when given, is the name you think it has now.

|  |  |
|---|---|
| Route | [`POST /api/account/sessions/{session_id}/label`](api.md#post-apiaccountsessionssession_idlabel) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `expect` | string or null | no |  | The name you think it has. Answers 409 if it has another. |
| `label` | string | yes | at most 80 characters | At most 80 characters. |
| `session_id` | string | yes |  | The device's id, from GET /api/account/sessions or GET /api/admin/users/{user_id}/sessions (list_my_sessions or admin_list_user_sessions over MCP). |

## list_my_sessions

Where your account is signed in, a page at a time: id, when it started and was last seen, the browser, and the name you gave it. Through an API key no device is current. next is the offset of the following page, or null on the last one.

|  |  |
|---|---|
| Route | [`GET /api/account/sessions`](api.md#get-apiaccountsessions) |
| Read only | yes |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `limit` | integer | no | 1 to 1000; default `200` | Rows to return. Default 200. |
| `offset` | integer | no | at least 0 | Rows to skip: the next value of the previous page. |

## list_team

People with an active account, a page at a time: id and display name. Use the id wherever another tool asks for a user. next is the offset of the following page, or null on the last one.

|  |  |
|---|---|
| Route | [`GET /api/team`](api.md#get-apiteam) |
| Read only | yes |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `limit` | integer | no | 1 to 1000; default `200` | Rows to return. Default 200. |
| `offset` | integer | no | at least 0 | Rows to skip: the next value of the previous page. |

## local_rides

What is usual at a point: its country and currency, the rideshare apps that work there, the informal rides that are common (tuk-tuks, moto-taxis, shared taxis), and the fares used to estimate them.

|  |  |
|---|---|
| Route | [`GET /api/journey/local`](api.md#get-apijourneylocal) |
| Read only | yes |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `lat` | number | no | -90 to 90 |  |
| `lon` | number | no | -180 to 180 |  |

## mint_api_key

Makes an agent key: acts as the same account as the calling key, an hour by default (expires_in_minutes, 1-1440, never past the calling key's expiry), with the calling key's role or a lower one. Use it to call this HTTP API directly, with Authorization: Bearer <credential>, for bulk work, large data or a route that has no MCP tool. It is revoked with the calling key, cannot make agent keys itself, and a key holds at most 5 live ones. Answers the key and its credential (shown only now), the server's base_url, the API reference's address and the address that revokes it.

|  |  |
|---|---|
| Route | [`POST /api/keys/self/mint`](api.md#post-apikeysselfmint) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `expires_in_minutes` | integer or null | no | 1 to 1440 | 1-1440 (24 hours). Default 60. Never later than the calling key's own expiry. |
| `name` | string | no | at most 80 characters | A label for the key list. Default: Agent key. |
| `role` | string | no | one of `admin`, `user`, `viewer` | Default: the calling key's role. May be lower, never higher. |

## my_storage

How many bytes your files use, and your quota (files.quota_bytes_per_user, always above 0).

|  |  |
|---|---|
| Route | [`GET /api/account/storage`](api.md#get-apiaccountstorage) |
| Read only | yes |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|

## observations_add

Keeps a price you saw for a route, so the outlook for that route can use it. currency, when left out, is the usual one where lat and lon are (US dollars without them). At most 50000 observations each (409).

|  |  |
|---|---|
| Route | [`POST /api/observations`](api.md#post-apiobservations) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `amount` | number | yes | 0 to 1000000000 | The price, in the currency. |
| `carrier` | string | no | at most 100 characters |  |
| `currency` | string | no |  | ISO 4217 code the amount is in. |
| `destination` | string | yes | 1 to 200 characters | Where to. |
| `fare_class` | string | no | at most 100 characters |  |
| `lat` | number or null | no | -90 to 90 | Where you are, to find the currency when currency is left out. |
| `lon` | number or null | no | -180 to 180 |  |
| `mode` | string | yes | one of `walk`, `bike`, `scooter`, `rental_bike`, `car`, `rental_car`, `taxi`, `rideshare`, `tuk_tuk`, `moto_taxi`, `shared_taxi`, `hitch`, `bus`, `coach`, `rail`, `high_speed_rail`, `long_distance_rail`, `night_rail`, `subway`, `tram`, `cable`, `on_demand`, `ferry`, `boat`, `cruise`, `flight`, `other` | The kind of ride, one of the planner's modes (flight, rail, bus, ...). |
| `notes` | string | no | at most 1000 characters |  |
| `number` | string | no | at most 100 characters | Flight or train number. |
| `origin` | string | yes | 1 to 200 characters | Where from: a place name, or an airport or station code. |
| `travel_date` | string | no |  | The day the trip is for, YYYY-MM-DD; empty when not known. |
| `trip_id` | string or null | no | at most 64 characters | The saved trip this belongs to, from trips_list. |

## observations_delete

Move a price you logged to the bin. It can be restored for ten minutes; after that it is gone. What a check recorded cannot be deleted (400). observations_restore brings it back.

|  |  |
|---|---|
| Route | [`POST /api/observations/{observation_id}/delete`](api.md#post-apiobservationsobservation_iddelete) |
| Read only | no |
| Destructive | yes |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `observation_id` | string | yes |  | The observation's id, from GET /api/observations (observations_list over MCP). |

## observations_delete_bulk

Runs observations_delete once per item: items holds each call's arguments, shared the arguments they have in common (an item's own win). In order; one failing does not stop the rest, and the reply says how each went. At most 100 items.

|  |  |
|---|---|
| Route | [`POST /api/bulk/observations/delete`](api.md#post-apibulkobservationsdelete) |
| Read only | no |
| Destructive | yes |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `items` | array of object | yes |  | One entry per thing to change: its id, and any field that differs from shared. |
| `items[].observation_id` | string | yes |  | The observation's id, from GET /api/observations (observations_list over MCP). |
| `shared` | object | no |  | Fields every item gets, unless the item sets its own. |

## observations_list

Your observations, newest first unless sorted, a page at a time: prices you logged (source seen), and what the checks of watched trips recorded. Filter by kind, source, route, mode, trip_id and q. next is the offset of the following page, or null on the last one.

|  |  |
|---|---|
| Route | [`GET /api/observations`](api.md#get-apiobservations) |
| Read only | yes |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `dir` | string | no | one of `asc`, `desc` | Default asc. |
| `kind` | any | no |  | Keep this kind: price, duration or delay. |
| `limit` | integer | no | 1 to 1000; default `200` | Rows to return. Default 200. |
| `mode` | any | no |  | Keep this kind of ride. |
| `offset` | integer | no | at least 0 | Rows to skip: the next value of the previous page. |
| `q` | string | no |  | Keep rows whose route, carrier, number or notes contain this, in any case. |
| `route` | string | no |  | Keep this route, such as CMH→MDW, in any case. |
| `sort` | string | no | one of `observed_at`, `travel_date`, `value`, `route`, `mode`, `created_at` | Field to sort the whole list by. Newest observed_at first when left out. |
| `source` | string | no |  | Keep this source, such as seen for the prices you logged yourself, or watch. |
| `trip_id` | string | no | at most 64 characters | Keep what was seen for this saved trip. |

## observations_outlook

For one route (and ride, when given): how many observations, the typical (median), low and high (10th and 90th percentile) and latest. Prices (kind=price) also come by days ahead and by weekday of travel, with a hint whether the latest is a good price; durations (kind=duration) by hour of departure and weekday; delays (kind=delay) per train number.

|  |  |
|---|---|
| Route | [`GET /api/observations/outlook`](api.md#get-apiobservationsoutlook) |
| Read only | yes |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `currency` | string | no |  | For prices, the currency to look at; the commonest when empty. |
| `kind` | string | no | one of `price`, `duration`, `delay`; default `price` | price (the default), duration or delay. |
| `mode` | any | no |  | Only this kind of ride; empty for every one. |
| `route` | string | no |  | Required: the route's key, as the observations show it: CMH→MDW, or place names joined by an arrow. |

## observations_restore

Bring back a price you deleted, while it is still in the bin.

|  |  |
|---|---|
| Route | [`POST /api/observations/{observation_id}/restore`](api.md#post-apiobservationsobservation_idrestore) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `observation_id` | string | yes |  | The observation's id, from GET /api/observations (observations_list over MCP). |

## observations_restore_bulk

Runs observations_restore once per item: items holds each call's arguments, shared the arguments they have in common (an item's own win). In order; one failing does not stop the rest, and the reply says how each went. At most 100 items.

|  |  |
|---|---|
| Route | [`POST /api/bulk/observations/restore`](api.md#post-apibulkobservationsrestore) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `items` | array of object | yes |  | One entry per thing to change: its id, and any field that differs from shared. |
| `items[].observation_id` | string | yes |  | The observation's id, from GET /api/observations (observations_list over MCP). |
| `shared` | object | no |  | Fields every item gets, unless the item sets its own. |

## observations_update

Changes the fields you give of a price you logged yourself; what is left out stays (an empty travel_date, carrier, number, fare_class or notes clears it). What a check recorded cannot be changed (400).

|  |  |
|---|---|
| Route | [`POST /api/observations/{observation_id}/update`](api.md#post-apiobservationsobservation_idupdate) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `amount` | number or null | no | 0 to 1000000000 | The price, in the currency. |
| `carrier` | string or null | no | at most 100 characters |  |
| `currency` | string or null | no |  | ISO 4217 code the amount is in. |
| `destination` | string or null | no | 1 to 200 characters | A place name, or an airport or station code. |
| `fare_class` | string or null | no | at most 100 characters |  |
| `mode` | string or null | no | one of `walk`, `bike`, `scooter`, `rental_bike`, `car`, `rental_car`, `taxi`, `rideshare`, `tuk_tuk`, `moto_taxi`, `shared_taxi`, `hitch`, `bus`, `coach`, `rail`, `high_speed_rail`, `long_distance_rail`, `night_rail`, `subway`, `tram`, `cable`, `on_demand`, `ferry`, `boat`, `cruise`, `flight`, `other` | The kind of ride. |
| `notes` | string or null | no | at most 1000 characters |  |
| `number` | string or null | no | at most 100 characters |  |
| `observation_id` | string | yes |  | The observation's id, from GET /api/observations (observations_list over MCP). |
| `origin` | string or null | no | 1 to 200 characters | A place name, or an airport or station code. |
| `travel_date` | string or null | no |  | The day the trip is for, YYYY-MM-DD; empty when not known. |

## paid_fares_add

Adds a fare you paid. country may be left out when lat and lon say where it was; currency, when left out, is the usual one of the country (US dollars when there is no country). paid_on is today (UTC) when left out. At most 5000 each (409).

|  |  |
|---|---|
| Route | [`POST /api/paid-fares`](api.md#post-apipaid-fares) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `amount` | number | yes | 0 to 1000000000 | What was paid, in the currency. |
| `cash` | boolean | no |  | Whether it was paid in cash. |
| `country` | string | no |  | ISO 3166 alpha-2 country code, such as TH; empty when not known. |
| `currency` | string | no |  | ISO 4217 code the amount is in. |
| `destination` | string | no | at most 200 characters |  |
| `lat` | number or null | no | -90 to 90 | Where it was paid, to find the country when country is left out. |
| `lon` | number or null | no | -180 to 180 |  |
| `meters` | number or null | no | 0 to 20000000 | How far the ride went, in meters. |
| `minutes` | number or null | no | at most 1000000 | How long the ride took, in minutes. |
| `mode` | string | yes | one of `walk`, `bike`, `scooter`, `rental_bike`, `car`, `rental_car`, `taxi`, `rideshare`, `tuk_tuk`, `moto_taxi`, `shared_taxi`, `hitch`, `bus`, `coach`, `rail`, `high_speed_rail`, `long_distance_rail`, `night_rail`, `subway`, `tram`, `cable`, `on_demand`, `ferry`, `boat`, `cruise`, `flight`, `other` | The kind of ride, one of the planner's modes (taxi, rideshare, tuk_tuk, bus, ...). |
| `notes` | string | no | at most 1000 characters |  |
| `origin` | string | no | at most 200 characters |  |
| `paid_on` | string | no |  | The day it was paid, YYYY-MM-DD. |
| `trip_id` | string or null | no | at most 64 characters | The saved trip this was part of, from trips_list. |

## paid_fares_delete

Move one of your paid fares to the bin. It can be restored for ten minutes; after that it is gone. paid_fares_restore brings it back.

|  |  |
|---|---|
| Route | [`POST /api/paid-fares/{fare_id}/delete`](api.md#post-apipaid-faresfare_iddelete) |
| Read only | no |
| Destructive | yes |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `fare_id` | string | yes |  | The paid fare's id, from GET /api/paid-fares (paid_fares_list over MCP). |

## paid_fares_delete_bulk

Runs paid_fares_delete once per item: items holds each call's arguments, shared the arguments they have in common (an item's own win). In order; one failing does not stop the rest, and the reply says how each went. At most 100 items.

|  |  |
|---|---|
| Route | [`POST /api/bulk/paid-fares/delete`](api.md#post-apibulkpaid-faresdelete) |
| Read only | no |
| Destructive | yes |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `items` | array of object | yes |  | One entry per thing to change: its id, and any field that differs from shared. |
| `items[].fare_id` | string | yes |  | The paid fare's id, from GET /api/paid-fares (paid_fares_list over MCP). |
| `shared` | object | no |  | Fields every item gets, unless the item sets its own. |

## paid_fares_list

The fares you logged as paid, newest paid_on first unless sorted, a page at a time. Filter by country, mode, and q (matches from, to and notes). next is the offset of the following page, or null on the last one.

|  |  |
|---|---|
| Route | [`GET /api/paid-fares`](api.md#get-apipaid-fares) |
| Read only | yes |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `country` | string | no |  | Keep the fares paid in this country. |
| `dir` | string | no | one of `asc`, `desc` | Default asc. |
| `limit` | integer | no | 1 to 1000; default `200` | Rows to return. Default 200. |
| `mode` | any | no |  | Keep the fares paid for this kind of ride. |
| `offset` | integer | no | at least 0 | Rows to skip: the next value of the previous page. |
| `q` | string | no |  | Keep fares whose from, to or notes contain this, in any case. |
| `sort` | string | no | one of `paid_on`, `amount`, `mode`, `country`, `origin`, `destination`, `created_at` | Field to sort the whole list by. Newest paid_on first when left out. |

## paid_fares_restore

Bring back a paid fare you deleted, while it is still in the bin.

|  |  |
|---|---|
| Route | [`POST /api/paid-fares/{fare_id}/restore`](api.md#post-apipaid-faresfare_idrestore) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `fare_id` | string | yes |  | The paid fare's id, from GET /api/paid-fares (paid_fares_list over MCP). |

## paid_fares_restore_bulk

Runs paid_fares_restore once per item: items holds each call's arguments, shared the arguments they have in common (an item's own win). In order; one failing does not stop the rest, and the reply says how each went. At most 100 items.

|  |  |
|---|---|
| Route | [`POST /api/bulk/paid-fares/restore`](api.md#post-apibulkpaid-faresrestore) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `items` | array of object | yes |  | One entry per thing to change: its id, and any field that differs from shared. |
| `items[].fare_id` | string | yes |  | The paid fare's id, from GET /api/paid-fares (paid_fares_list over MCP). |
| `shared` | object | no |  | Fields every item gets, unless the item sets its own. |

## paid_fares_summary

For one country (or every country when empty), per kind of ride and currency: how many fares, the median amount, median per km (fares of 500 m or more) and per minute, the first and last day, a suggested rate in the shape of fares_set (to compare with the defaults), and the history of what was paid, oldest first, at most 200 points.

|  |  |
|---|---|
| Route | [`GET /api/paid-fares/summary`](api.md#get-apipaid-faressummary) |
| Read only | yes |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `country` | string | no |  | ISO 3166 alpha-2 country code; empty for every country. |

## paid_fares_update

Changes the fields you give of one of your paid fares; what is left out stays (an empty country or trip_id clears it; meters and minutes cannot be cleared, only changed).

|  |  |
|---|---|
| Route | [`POST /api/paid-fares/{fare_id}/update`](api.md#post-apipaid-faresfare_idupdate) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `amount` | number or null | no | 0 to 1000000000 | What was paid, in the currency. |
| `cash` | boolean or null | no |  |  |
| `country` | string or null | no |  | ISO 3166 alpha-2 country code, such as TH; empty when not known. |
| `currency` | string or null | no |  | ISO 4217 code the amount is in. |
| `destination` | string or null | no | at most 200 characters |  |
| `fare_id` | string | yes |  | The paid fare's id, from GET /api/paid-fares (paid_fares_list over MCP). |
| `meters` | number or null | no | 0 to 20000000 | How far the ride went, in meters. |
| `minutes` | number or null | no | at most 1000000 | How long the ride took, in minutes. |
| `mode` | string or null | no | one of `walk`, `bike`, `scooter`, `rental_bike`, `car`, `rental_car`, `taxi`, `rideshare`, `tuk_tuk`, `moto_taxi`, `shared_taxi`, `hitch`, `bus`, `coach`, `rail`, `high_speed_rail`, `long_distance_rail`, `night_rail`, `subway`, `tram`, `cable`, `on_demand`, `ferry`, `boat`, `cruise`, `flight`, `other` | The kind of ride. |
| `notes` | string or null | no | at most 1000 characters |  |
| `origin` | string or null | no | at most 200 characters |  |
| `paid_on` | string or null | no |  | The day it was paid, YYYY-MM-DD. |
| `trip_id` | string or null | no | at most 64 characters | The saved trip this was part of, from trips_list. |

## plan_journey

Plans a trip through its points with every source at once: transit timetables (Transitous, and HERE or Google with a key), the whole way by road (taxi, rideshare, tuk-tuk, rental car...), and estimated flights, with a ride to the nearest major stops when a point is off the network. Legs in fixed are planned around as given. Times are UTC; costs are in the currency where each leg is paid, and estimate is true where nobody quoted a price. Each gap's itineraries are best first by sort; trip joins the best of every gap. A leg's options are other rides for the same stretch, already priced.

|  |  |
|---|---|
| Route | [`POST /api/journey/plan`](api.md#post-apijourneyplan) |
| Read only | yes |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `arrive_by` | boolean | no |  |  |
| `count` | integer | no | 1 to 12; default `6` |  |
| `fixed` | array of object | no |  |  |
| `fixed[].amount` | number or null | no | at least 0 |  |
| `fixed[].cash` | boolean | no |  |  |
| `fixed[].currency` | string | no | at most 3 characters |  |
| `fixed[].gap` | integer | yes | 0 to 10 |  |
| `fixed[].minutes` | number or null | no | at most 20160 |  |
| `fixed[].mode` | string | yes | one of `walk`, `bike`, `scooter`, `rental_bike`, `car`, `rental_car`, `taxi`, `rideshare`, `tuk_tuk`, `moto_taxi`, `shared_taxi`, `hitch`, `bus`, `coach`, `rail`, `high_speed_rail`, `long_distance_rail`, `night_rail`, `subway`, `tram`, `cable`, `on_demand`, `ferry`, `boat`, `cruise`, `flight`, `other` |  |
| `fixed[].notes` | string | no | at most 500 characters |  |
| `hail` | array of string | no |  | Rides to offer for road legs, preferred first; empty for what is usual there. |
| `main` | string | no | one of ``, `train`, `bus`, `ferry` | The long ride you want: its nearest stations at each end are found, and the way to and from them planned with every other mode (local bus, ride, walk). Empty for no preference. |
| `max_access_minutes` | integer | no | 5 to 240; default `60` |  |
| `max_walk_minutes` | integer | no | 1 to 90; default `20` |  |
| `modes` | array of string | no |  | Modes you are willing to use; empty for all. |
| `points` | array of object | yes |  |  |
| `points[].lat` | number | yes | -90 to 90 |  |
| `points[].lon` | number | yes | -180 to 180 |  |
| `points[].name` | string | no | at most 200 characters |  |
| `sort` | string | no | one of `fastest`, `cheapest`, `transfers`, `informal`; default `fastest` |  |
| `when` | string | no | at most 40 characters | ISO 8601 time; empty for now. |

## rename_account

Change your own display name (1-80 characters). expect, when given, is the name you think it has now; if someone changed it meanwhile the rename is refused with the current name, so nothing is overwritten unseen.

|  |  |
|---|---|
| Route | [`POST /api/account/rename`](api.md#post-apiaccountrename) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `display_name` | string | yes | 1 to 80 characters |  |
| `expect` | string or null | no |  |  |

## resolve_place

One point from what someone typed or pasted: "lat, lon", a Google or Apple Maps link (short links too), or a name or address (the best match).

|  |  |
|---|---|
| Route | [`POST /api/places/resolve`](api.md#post-apiplacesresolve) |
| Read only | yes |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `place_id` | string | no |  | The place_id of a suggestion from GET /api/places/suggest; text is looked up if it cannot be read. |
| `text` | string | yes | 1 to 2000 characters |  |

## revoke_my_other_sessions

End every session your account has: through an API key there is no current device to keep, so every browser signs in again. API keys keep working. Answers with how many were removed.

|  |  |
|---|---|
| Route | [`POST /api/account/sessions/revoke-others`](api.md#post-apiaccountsessionsrevoke-others) |
| Read only | no |
| Destructive | yes |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|

## revoke_my_session

End one of your signed-in sessions; that browser has to sign in again.

|  |  |
|---|---|
| Route | [`POST /api/account/sessions/{session_id}/revoke`](api.md#post-apiaccountsessionssession_idrevoke) |
| Read only | no |
| Destructive | yes |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `session_id` | string | yes |  | The device's id, from GET /api/account/sessions or GET /api/admin/users/{user_id}/sessions (list_my_sessions or admin_list_user_sessions over MCP). |

## revoke_my_session_bulk

Runs revoke_my_session once per item: items holds each call's arguments, shared the arguments they have in common (an item's own win). In order; one failing does not stop the rest, and the reply says how each went. At most 100 items.

|  |  |
|---|---|
| Route | [`POST /api/bulk/account/sessions/revoke`](api.md#post-apibulkaccountsessionsrevoke) |
| Read only | no |
| Destructive | yes |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `items` | array of object | yes |  | One entry per thing to change: its id, and any field that differs from shared. |
| `items[].session_id` | string | yes |  | The device's id, from GET /api/account/sessions or GET /api/admin/users/{user_id}/sessions (list_my_sessions or admin_list_user_sessions over MCP). |
| `shared` | object | no |  | Fields every item gets, unless the item sets its own. |

## ride_options

Between two stops of a planned trip, every departure of every bus, train and ferry operator within hours of when (under 60 km: within 4 hours, with metros and trams), the same stretch by road, and estimated flights when it is far enough. Each ride has the links where it is booked, with the cities and date filled in where the seller's site takes them. book is where the leg as planned is booked; compare lists sites that search every operator. When nothing leaves in time, the next few departures after it are listed. Use it on each leg of a plan_journey itinerary. Nothing is booked: the links open the seller's site.

|  |  |
|---|---|
| Route | [`POST /api/journey/options`](api.md#post-apijourneyoptions) |
| Read only | yes |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `destination` | object | yes |  |  |
| `destination.lat` | number | yes | -90 to 90 |  |
| `destination.lon` | number | yes | -180 to 180 |  |
| `destination.name` | string | no | at most 200 characters |  |
| `hours` | integer | no | 1 to 72; default `24` |  |
| `mode` | string | no | at most 40 characters | The leg's mode as planned. |
| `operator` | string | no | at most 200 characters | Who runs the leg as planned, to say where that ride is booked. |
| `origin` | object | yes |  |  |
| `origin.lat` | number | yes | -90 to 90 |  |
| `origin.lon` | number | yes | -180 to 180 |  |
| `origin.name` | string | no | at most 200 characters |  |
| `planned_start` | string | no | at most 40 characters | When the leg as planned leaves, ISO 8601: the date its booking links ask for. |
| `when` | string | no | at most 40 characters | ISO 8601 time to list departures from; empty for now. |

## routing_engine_test

Asks the engine for a short drive in Ohio (Columbus to Delaware) with the key your plans would use, and says whether it answered; a flight, train or price data source gets its cheapest call instead. Not cached, so it spends one request.

|  |  |
|---|---|
| Route | [`POST /api/providers/{engine}/test`](api.md#post-apiprovidersenginetest) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `engine` | string | yes |  | The engine: valhalla, osrm, ors, graphhopper, tomtom, here, mapbox, google, aerodatabox, aviationstack, travelpayouts, serpapi, parsebot. |

## routing_engines

Every routing engine the trip planner can ask for a drive: whether you have your own key (never the key itself), whether the owner shares one, which your plans use, and whether it can be asked now.

|  |  |
|---|---|
| Route | [`GET /api/providers`](api.md#get-apiproviders) |
| Read only | yes |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|

## search_places

Places, stops and stations matching a name, nearest to near_lat/near_lon first when given.

|  |  |
|---|---|
| Route | [`GET /api/places/search`](api.md#get-apiplacessearch) |
| Read only | yes |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `near_lat` | number or null | no | -90 to 90 |  |
| `near_lon` | number or null | no | -180 to 180 |  |
| `q` | string | no | at most 200 characters |  |

## set_place_search

Sends your place searches to Google or to OpenStreetMap.

|  |  |
|---|---|
| Route | [`POST /api/account/place-search`](api.md#post-apiaccountplace-search) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `source` | string | yes | one of `google`, `osm` | google needs a Google key, yours or the owner's shared one; osm needs none. |

## set_shortcuts

Replace your changed keyboard shortcuts: action name to binding, such as "search": "Mod+K" (Mod is Cmd on a Mac, Ctrl elsewhere). Send the whole set; an empty binding switches a key off, and {} puts every key back to its default. whoami shows the current set.

|  |  |
|---|---|
| Route | [`POST /api/account/shortcuts`](api.md#post-apiaccountshortcuts) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `shortcuts` | map of string | yes |  | Action name to binding, such as "search": "Mod+K". Mod is Cmd on a Mac and Ctrl elsewhere. Only changed shortcuts are listed; an empty binding switches that key off. Replaces the whole set; {} puts every key back to its default. |

## set_theme

Switch to another theme from your list (or the defaults), by its id.

|  |  |
|---|---|
| Route | [`POST /api/account/theme`](api.md#post-apiaccounttheme) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `theme_id` | string | yes |  | A theme's id. Empty for the first in the list. |

## set_themes

Replace your whole list of color themes (1 to 40) and pick the one you use. themes: null goes back to following the app's defaults. A theme is the Theme schema in the API reference (config/api.json): id, name, mode light|dark, accent, second, and optional colors as #rrggbb. whoami shows the current list.

|  |  |
|---|---|
| Route | [`POST /api/account/themes`](api.md#post-apiaccountthemes) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `builtins` | integer | no |  | Which built-in themes this list has seen: the highest since in Theme.builtIn (static/js/theme.js) when it was saved. Built-in themes added after that join the list the browser shows. Left out: 0, the first ones. |
| `theme_id` | string | no |  | The theme you use. |
| `themes` | array of object or null | no |  | Your whole list, 1 to 40 themes. null goes back to following the app's defaults. |
| `themes[].accent` | string | yes |  | The main color: what you can press. |
| `themes[].background` | string | no |  | The page. Left out: the mode's own. |
| `themes[].button` | object or null | no |  | How the theme's buttons look. A choice left out is the default (rounded, normal, raised, normal). |
| `themes[].button.case` | string | no | one of `normal`, `upper` |  |
| `themes[].button.depth` | string | no | one of `flat`, `raised`, `glossy` |  |
| `themes[].button.shape` | string | no | one of `square`, `soft`, `rounded`, `pill` |  |
| `themes[].button.weight` | string | no | one of `normal`, `medium`, `bold` |  |
| `themes[].dark` | object or null | no |  | A light theme's colors for dark mode, kept while it is light. Switching the theme to dark swaps them in. A light theme's light (or a dark theme's dark) is dropped. |
| `themes[].dark.accent` | string | yes |  | The main color: what you can press. |
| `themes[].dark.background` | string | no |  | The page. Left out: the mode's own. |
| `themes[].dark.overrides` | map of string | no |  | Worked-out colors replaced by name: text, accent, accentFg, accentText, second, secondFg, secondText, link, navLink, background, surface, nested, chrome, bar (the bar across the top), barText, info, infoBorder, border, rowOdd and rowEven (alternating table rows), and for each button variant V (Secondary, Success, Danger, Warning, Info, Light, Dark) btnV, btnVFg and btnVText. Leaving one out puts the readable color back. |
| `themes[].dark.second` | string | yes |  | Says where you are: active nav item, headings, info. |
| `themes[].dark.surface` | string | no |  | Cards. Left out: the mode's own. |
| `themes[].id` | string | yes |  | Lower-case letters, digits, - and _, up to 32. |
| `themes[].light` | object or null | no |  | A dark theme's colors for light mode, kept while it is dark. Switching the theme to light swaps them in. |
| `themes[].light.accent` | string | yes |  | The main color: what you can press. |
| `themes[].light.background` | string | no |  | The page. Left out: the mode's own. |
| `themes[].light.overrides` | map of string | no |  | Worked-out colors replaced by name: text, accent, accentFg, accentText, second, secondFg, secondText, link, navLink, background, surface, nested, chrome, bar (the bar across the top), barText, info, infoBorder, border, rowOdd and rowEven (alternating table rows), and for each button variant V (Secondary, Success, Danger, Warning, Info, Light, Dark) btnV, btnVFg and btnVText. Leaving one out puts the readable color back. |
| `themes[].light.second` | string | yes |  | Says where you are: active nav item, headings, info. |
| `themes[].light.surface` | string | no |  | Cards. Left out: the mode's own. |
| `themes[].mode` | string | yes | one of `light`, `dark` |  |
| `themes[].name` | string | yes |  | 1 to 60 characters. |
| `themes[].overrides` | map of string | no |  | Worked-out colors replaced by name: text, accent, accentFg, accentText, second, secondFg, secondText, link, navLink, background, surface, nested, chrome, bar (the bar across the top), barText, info, infoBorder, border, rowOdd and rowEven (alternating table rows), and for each button variant V (Secondary, Success, Danger, Warning, Info, Light, Dark) btnV, btnVFg and btnVText. Leaving one out puts the readable color back. |
| `themes[].second` | string | yes |  | Says where you are: active nav item, headings, info. |
| `themes[].surface` | string | no |  | Cards. Left out: the mode's own. |

## sweep_journey

Plans the same trip from every step between when and until (every every_minutes, at most 24 times, within 31 days) and answers, for each time, the best trip by sort and the best of each kind (transit, the whole way by road, a flight), without map lines. Transit timetables are what change with the time; road times have no traffic and flights are estimates. Plan the time you pick with plan_journey.

|  |  |
|---|---|
| Route | [`POST /api/journey/sweep`](api.md#post-apijourneysweep) |
| Read only | yes |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `arrive_by` | boolean | no |  |  |
| `count` | integer | no | 1 to 12; default `6` |  |
| `every_minutes` | integer | no | 15 to 10080; default `60` |  |
| `fixed` | array of object | no |  |  |
| `fixed[].amount` | number or null | no | at least 0 |  |
| `fixed[].cash` | boolean | no |  |  |
| `fixed[].currency` | string | no | at most 3 characters |  |
| `fixed[].gap` | integer | yes | 0 to 10 |  |
| `fixed[].minutes` | number or null | no | at most 20160 |  |
| `fixed[].mode` | string | yes | one of `walk`, `bike`, `scooter`, `rental_bike`, `car`, `rental_car`, `taxi`, `rideshare`, `tuk_tuk`, `moto_taxi`, `shared_taxi`, `hitch`, `bus`, `coach`, `rail`, `high_speed_rail`, `long_distance_rail`, `night_rail`, `subway`, `tram`, `cable`, `on_demand`, `ferry`, `boat`, `cruise`, `flight`, `other` |  |
| `fixed[].notes` | string | no | at most 500 characters |  |
| `hail` | array of string | no |  | Rides to offer for road legs, preferred first; empty for what is usual there. |
| `main` | string | no | one of ``, `train`, `bus`, `ferry` | The long ride you want: its nearest stations at each end are found, and the way to and from them planned with every other mode (local bus, ride, walk). Empty for no preference. |
| `max_access_minutes` | integer | no | 5 to 240; default `60` |  |
| `max_walk_minutes` | integer | no | 1 to 90; default `20` |  |
| `modes` | array of string | no |  | Modes you are willing to use; empty for all. |
| `points` | array of object | yes |  |  |
| `points[].lat` | number | yes | -90 to 90 |  |
| `points[].lon` | number | yes | -180 to 180 |  |
| `points[].name` | string | no | at most 200 characters |  |
| `sort` | string | no | one of `fastest`, `cheapest`, `transfers`, `informal`; default `fastest` |  |
| `until` | string | no | at most 40 characters | ISO 8601 time of the last departure (or arrival) to try. |
| `when` | string | no | at most 40 characters | ISO 8601 time; empty for now. |

## trips_check

Runs one check of one of your saved trips now, which can take half a minute, and answers what it recorded. Works for a trip that is not watched; for one that is, it also sets the watch's last run and next run.

|  |  |
|---|---|
| Route | [`POST /api/trips/{trip_id}/check`](api.md#post-apitripstrip_idcheck) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `trip_id` | string | yes |  | The trip's id, from GET /api/trips (trips_list over MCP). |

## trips_delete

Move one of your saved trips to the bin. It can be restored for ten minutes; after that it is gone. trips_restore brings it back.

|  |  |
|---|---|
| Route | [`POST /api/trips/{trip_id}/delete`](api.md#post-apitripstrip_iddelete) |
| Read only | no |
| Destructive | yes |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `trip_id` | string | yes |  | The trip's id, from GET /api/trips (trips_list over MCP). |

## trips_delete_bulk

Runs trips_delete once per item: items holds each call's arguments, shared the arguments they have in common (an item's own win). In order; one failing does not stop the rest, and the reply says how each went. At most 100 items.

|  |  |
|---|---|
| Route | [`POST /api/bulk/trips/delete`](api.md#post-apibulktripsdelete) |
| Read only | no |
| Destructive | yes |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `items` | array of object | yes |  | One entry per thing to change: its id, and any field that differs from shared. |
| `items[].trip_id` | string | yes |  | The trip's id, from GET /api/trips (trips_list over MCP). |
| `shared` | object | no |  | Fields every item gets, unless the item sets its own. |

## trips_get

One saved trip in full: the ask that planned it (to plan it again with plan_journey) and the itinerary chosen.

|  |  |
|---|---|
| Route | [`GET /api/trips/{trip_id}`](api.md#get-apitripstrip_id) |
| Read only | yes |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `trip_id` | string | yes |  | The trip's id, from GET /api/trips (trips_list over MCP). |

## trips_list

Your saved trips, newest first unless sorted, a page at a time: name, from and to, start and end (UTC), duration, costs and when saved. trips_get has the legs. next is the offset of the following page, or null on the last one.

|  |  |
|---|---|
| Route | [`GET /api/trips`](api.md#get-apitrips) |
| Read only | yes |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `dir` | string | no | one of `asc`, `desc` | Default asc. |
| `limit` | integer | no | 1 to 1000; default `200` | Rows to return. Default 200. |
| `offset` | integer | no | at least 0 | Rows to skip: the next value of the previous page. |
| `q` | string | no |  | Keep trips whose name, notes, start or end contain this, in any case. |
| `sort` | string | no | one of `name`, `from_name`, `to_name`, `start`, `seconds`, `created_at` | Field to sort the whole list by. Rows without it go last. |

## trips_restore

Bring back a trip you deleted, while it is still in the bin.

|  |  |
|---|---|
| Route | [`POST /api/trips/{trip_id}/restore`](api.md#post-apitripstrip_idrestore) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `trip_id` | string | yes |  | The trip's id, from GET /api/trips (trips_list over MCP). |

## trips_restore_bulk

Runs trips_restore once per item: items holds each call's arguments, shared the arguments they have in common (an item's own win). In order; one failing does not stop the rest, and the reply says how each went. At most 100 items.

|  |  |
|---|---|
| Route | [`POST /api/bulk/trips/restore`](api.md#post-apibulktripsrestore) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `items` | array of object | yes |  | One entry per thing to change: its id, and any field that differs from shared. |
| `items[].trip_id` | string | yes |  | The trip's id, from GET /api/trips (trips_list over MCP). |
| `shared` | object | no |  | Fields every item gets, unless the item sets its own. |

## trips_save

Keeps a planned trip under a name: pass the ask you planned with and the itinerary you chose. At most 512 KB of both together (413 over that), and 1000 saved trips each (409).

|  |  |
|---|---|
| Route | [`POST /api/trips`](api.md#post-apitrips) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `ask` | object | yes |  | The body that was sent to POST /api/journey/plan. |
| `ask.arrive_by` | boolean | no |  |  |
| `ask.count` | integer | no | 1 to 12; default `6` |  |
| `ask.fixed` | array of object | no |  |  |
| `ask.fixed[].amount` | number or null | no | at least 0 |  |
| `ask.fixed[].cash` | boolean | no |  |  |
| `ask.fixed[].currency` | string | no | at most 3 characters |  |
| `ask.fixed[].gap` | integer | yes | 0 to 10 |  |
| `ask.fixed[].minutes` | number or null | no | at most 20160 |  |
| `ask.fixed[].mode` | string | yes | one of `walk`, `bike`, `scooter`, `rental_bike`, `car`, `rental_car`, `taxi`, `rideshare`, `tuk_tuk`, `moto_taxi`, `shared_taxi`, `hitch`, `bus`, `coach`, `rail`, `high_speed_rail`, `long_distance_rail`, `night_rail`, `subway`, `tram`, `cable`, `on_demand`, `ferry`, `boat`, `cruise`, `flight`, `other` |  |
| `ask.fixed[].notes` | string | no | at most 500 characters |  |
| `ask.hail` | array of string | no |  | Rides to offer for road legs, preferred first; empty for what is usual there. |
| `ask.main` | string | no | one of ``, `train`, `bus`, `ferry` | The long ride you want: its nearest stations at each end are found, and the way to and from them planned with every other mode (local bus, ride, walk). Empty for no preference. |
| `ask.max_access_minutes` | integer | no | 5 to 240; default `60` |  |
| `ask.max_walk_minutes` | integer | no | 1 to 90; default `20` |  |
| `ask.modes` | array of string | no |  | Modes you are willing to use; empty for all. |
| `ask.points` | array of object | yes |  |  |
| `ask.points[].lat` | number | yes | -90 to 90 |  |
| `ask.points[].lon` | number | yes | -180 to 180 |  |
| `ask.points[].name` | string | no | at most 200 characters |  |
| `ask.sort` | string | no | one of `fastest`, `cheapest`, `transfers`, `informal`; default `fastest` |  |
| `ask.when` | string | no | at most 40 characters | ISO 8601 time; empty for now. |
| `itinerary` | object | yes |  | The itinerary to keep: a trip or one of its gaps' itineraries, as the plan answered it. |
| `itinerary.cash` | boolean | yes |  |  |
| `itinerary.costs` | map of number | yes |  |  |
| `itinerary.end` | string | yes |  |  |
| `itinerary.hail_seconds` | integer | yes |  |  |
| `itinerary.legs` | array of object | yes |  |  |
| `itinerary.legs[].coords` | array of array of number | no |  |  |
| `itinerary.legs[].cost` | object or null | no |  |  |
| `itinerary.legs[].cost.amount` | number | yes |  |  |
| `itinerary.legs[].cost.cash` | boolean | no |  |  |
| `itinerary.legs[].cost.currency` | string | yes |  |  |
| `itinerary.legs[].cost.estimate` | boolean | no | default `true` |  |
| `itinerary.legs[].destination` | object | yes |  |  |
| `itinerary.legs[].destination.lat` | number | yes |  |  |
| `itinerary.legs[].destination.lon` | number | yes |  |  |
| `itinerary.legs[].destination.name` | string | yes |  |  |
| `itinerary.legs[].destination.stop_id` | string | no |  |  |
| `itinerary.legs[].end` | string | no |  |  |
| `itinerary.legs[].family` | string | yes |  |  |
| `itinerary.legs[].headsign` | string | no |  |  |
| `itinerary.legs[].line` | string | no |  |  |
| `itinerary.legs[].links` | array of object | no |  |  |
| `itinerary.legs[].links[].label` | string | yes |  |  |
| `itinerary.legs[].links[].url` | string | yes |  |  |
| `itinerary.legs[].live` | object or null | no |  |  |
| `itinerary.legs[].live.delay_minutes` | number or null | no |  |  |
| `itinerary.legs[].live.note` | string | no |  |  |
| `itinerary.legs[].live.source` | string | no |  |  |
| `itinerary.legs[].live.state` | string | yes | one of `on_time`, `late`, `early`, `cancelled`, `scheduled` |  |
| `itinerary.legs[].live.updated` | string | no |  |  |
| `itinerary.legs[].locked` | boolean | no |  |  |
| `itinerary.legs[].meters` | number | no |  |  |
| `itinerary.legs[].mode` | string | yes |  |  |
| `itinerary.legs[].notes` | string | no |  |  |
| `itinerary.legs[].number` | string | no |  |  |
| `itinerary.legs[].operator` | string | no |  |  |
| `itinerary.legs[].options` | array of object | no |  |  |
| `itinerary.legs[].options[].cost` | object or null | no |  |  |
| `itinerary.legs[].options[].cost.amount` | number | yes |  |  |
| `itinerary.legs[].options[].cost.cash` | boolean | no |  |  |
| `itinerary.legs[].options[].cost.currency` | string | yes |  |  |
| `itinerary.legs[].options[].cost.estimate` | boolean | no | default `true` |  |
| `itinerary.legs[].options[].links` | array of object | no |  |  |
| `itinerary.legs[].options[].links[].label` | string | yes |  |  |
| `itinerary.legs[].options[].links[].url` | string | yes |  |  |
| `itinerary.legs[].options[].mode` | string | yes |  |  |
| `itinerary.legs[].options[].seconds` | number | yes |  |  |
| `itinerary.legs[].origin` | object | yes |  |  |
| `itinerary.legs[].origin.lat` | number | yes |  |  |
| `itinerary.legs[].origin.lon` | number | yes |  |  |
| `itinerary.legs[].origin.name` | string | yes |  |  |
| `itinerary.legs[].origin.stop_id` | string | no |  |  |
| `itinerary.legs[].scheduled` | boolean | no |  |  |
| `itinerary.legs[].seconds` | number | yes |  |  |
| `itinerary.legs[].source` | string | no |  |  |
| `itinerary.legs[].start` | string | no |  |  |
| `itinerary.legs[].uncertain` | boolean | no |  |  |
| `itinerary.legs[].wait_before` | number | no |  |  |
| `itinerary.seconds` | integer | yes |  |  |
| `itinerary.sources` | array of string | yes |  |  |
| `itinerary.start` | string | yes |  |  |
| `itinerary.transfers` | integer | yes |  |  |
| `itinerary.uncertain_seconds` | integer | yes |  |  |
| `itinerary.waiting_seconds` | integer | yes |  |  |
| `itinerary.walk_seconds` | integer | yes |  |  |
| `itinerary.warnings` | array of string | yes |  |  |
| `name` | string | yes | at most 120 characters | 1-120 characters. |
| `notes` | string | no | at most 2000 characters |  |

## trips_unwatch

Switches the watch of one of your saved trips off. What it recorded is kept.

|  |  |
|---|---|
| Route | [`POST /api/trips/{trip_id}/unwatch`](api.md#post-apitripstrip_idunwatch) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `trip_id` | string | yes |  | The trip's id, from GET /api/trips (trips_list over MCP). |

## trips_update

Gives one of your trips a new name and/or new notes; what is left out stays. expect, when given, is the name you think it has now; a rename made meanwhile is refused with the current name.

|  |  |
|---|---|
| Route | [`POST /api/trips/{trip_id}/update`](api.md#post-apitripstrip_idupdate) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `expect` | string or null | no |  | The name you think it has. Answers 409 if it has another. |
| `name` | string or null | no | at most 120 characters | A new name, 1-120 characters. |
| `notes` | string or null | no | at most 2000 characters | New notes (empty clears them). |
| `trip_id` | string | yes |  | The trip's id, from GET /api/trips (trips_list over MCP). |

## trips_watch

Has one of your saved trips checked every so often: its time and cost are planned again, and the fares of its flights and Amtrak trains and the delay of its train are looked up where a key allows, each time kept as observations. It is first checked within 30 minutes. At most 50 watched trips each (409).

|  |  |
|---|---|
| Route | [`POST /api/trips/{trip_id}/watch`](api.md#post-apitripstrip_idwatch) |
| Read only | no |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `every_hours` | integer or null | no | 6 to 720 | Hours between checks, 6 or more. 24 when left out, or the watch's own when it has one. |
| `trip_id` | string | yes |  | The trip's id, from GET /api/trips (trips_list over MCP). |

## watches_list

Your watches, the soonest due first: the saved trip, whether it is on, how often it is checked, when it last ran and what went wrong, and when it runs next. next is the offset of the following page, or null on the last one.

|  |  |
|---|---|
| Route | [`GET /api/watches`](api.md#get-apiwatches) |
| Read only | yes |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `limit` | integer | no | 1 to 1000; default `200` | Rows to return. Default 200. |
| `offset` | integer | no | at least 0 | Rows to skip: the next value of the previous page. |

## ways_to_network

From a point, the busiest transit stops in reach and the ride to each, quickest first: how to get back onto the mainline from wherever you are.

|  |  |
|---|---|
| Route | [`POST /api/journey/network`](api.md#post-apijourneynetwork) |
| Read only | yes |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|
| `hail` | array of string | no |  |  |
| `lat` | number | yes | -90 to 90 |  |
| `lon` | number | yes | -180 to 180 |  |
| `modes` | array of string | no |  |  |
| `name` | string | no | at most 200 characters |  |

## whoami

The account this API key belongs to, the role it acts with (role -- never higher than the key's own scope), and the account's own role.

|  |  |
|---|---|
| Route | [`GET /api/me`](api.md#get-apime) |
| Read only | yes |
| Destructive | no |

**Arguments**

| Field | Type | Required | Limits | Description |
|---|---|---|---|---|

## HTTP only

Routes an API key may call that have no tool, and why.

| Route | Why |
|---|---|
| [`GET /api/admin/users/{user_id}/keys`](api.md#get-apiadminusersuser_idkeys) | Manages API keys, which no MCP tool does. |
| [`GET /api/api.json`](api.md#get-apiapijson) | The API reference itself; GET /api/mcp.json is the MCP one. |
| [`GET /api/api.md`](api.md#get-apiapimd) | The API reference itself, for people; GET /api/api.json is the same as JSON. |
| [`GET /api/mcp.json`](api.md#get-apimcpjson) | The MCP reference itself; tools/list gives the same list. |
| [`GET /api/mcp.md`](api.md#get-apimcpmd) | The MCP reference itself, for people; tools/list gives the same list. |
| [`GET /api/owner/instances`](api.md#get-apiownerinstances) | For ProjectPortal's control key, which calls the HTTP API; an MCP connection works inside one instance. |
| [`GET /api/places/suggest`](api.md#get-apiplacessuggest) | for a search box; search_places answers finished text, with coordinates |
| [`GET /metrics`](api.md#get-metrics) | Scraped by Prometheus over HTTP. |
| [`POST /api/admin/keys/{key_id}/revoke`](api.md#post-apiadminkeyskey_idrevoke) | Manages API keys, which no MCP tool does. |
| [`POST /api/admin/users/{user_id}/export`](api.md#post-apiadminusersuser_idexport) | a transfer bundle is a binary stream |
| [`POST /api/admin/users/{user_id}/import`](api.md#post-apiadminusersuser_idimport) | a transfer bundle is a binary stream |
| [`POST /api/admin/users/{user_id}/keys`](api.md#post-apiadminusersuser_idkeys) | Makes an API key, which no MCP tool does. |
| [`POST /api/files/{file_id}/chunks/{index}`](api.md#post-apifilesfile_idchunksindex) | File bytes: MCP messages are JSON, and clients cap their size. files_start_upload says where to send each piece, with the same key. |
| [`POST /api/keys/self/revoke`](api.md#post-apikeysselfrevoke) | Revokes the calling key: over MCP it would end the connection's own key. |
| [`POST /api/keys/self/rotate`](api.md#post-apikeysselfrotate) | Makes an API key's credential, which no MCP tool does. |
| [`POST /api/logout`](api.md#post-apilogout) | Ends a browser session; a key has none to end. |
| [`POST /api/logs/events`](api.md#post-apilogsevents) | The browser's own activity reports (track.js), not an action. |
| [`POST /api/owner/instances`](api.md#post-apiownerinstances) | For ProjectPortal's control key, which calls the HTTP API; an MCP connection works inside one instance. |
| [`POST /api/owner/instances/{iid}/admins`](api.md#post-apiownerinstancesiidadmins) | For ProjectPortal's control key, which calls the HTTP API; an MCP connection works inside one instance. |
| [`POST /api/owner/instances/{iid}/rename`](api.md#post-apiownerinstancesiidrename) | For ProjectPortal's control key, which calls the HTTP API; an MCP connection works inside one instance. |
| [`POST /api/owner/instances/{iid}/users/{user_id}/move`](api.md#post-apiownerinstancesiidusersuser_idmove) | For ProjectPortal's control key, which calls the HTTP API; an MCP connection works inside one instance. |
| [`POST /api/portal/owner-login-link`](api.md#post-apiportalowner-login-link) | ProjectPortal's own call: a way in as the owner is never an agent's tool. |
| [`POST /mcp`](api.md#post-mcp) | The MCP endpoint itself. |
