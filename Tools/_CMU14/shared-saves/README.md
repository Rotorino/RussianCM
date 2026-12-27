# Shared player saves

Main and PvE must run the same save protocol when they share PostgreSQL.
Install the matching patch on both branches before opening either server to players.
SQLite continues to use the standalone save path.

## Rollout

1. Check that the database runs PostgreSQL 14 or newer and that both server clocks are synchronized.
   The interval union uses multiranges and UTC timestamps.
2. Close admission on both servers, stop them gracefully to flush active sessions and take a database backup.
   Keep the previous binaries available. Do not run an older snapshot writer against the updated servers.
3. Start the updated Main with admission closed. Wait for migration
   `20261226000000_CmuSharedPlaytime` to complete. It adds two tables and one function.
   Existing lifetime totals stay in place. PvE should use `cmu.game.shared_postgres = true` so Main owns migrations.
4. Check privileges for the secondary login. In addition to its existing game table permissions,
   the secondary needs the following grants. Substitute the configured login if it differs.

```sql
GRANT SELECT, INSERT, UPDATE ON TABLE cmu_tracker_coverage TO cm14_pve;
GRANT SELECT, INSERT, DELETE ON TABLE cmu_playtime_receipt TO cm14_pve;
GRANT EXECUTE ON FUNCTION cmu_credit_playtime(uuid, jsonb) TO cm14_pve;
```

5. Start the matching PvE build. Verify both instances can load a test account, save playtime
   and persist profile edits. Check both logs for failed batches before reopening admission.
   For rollback, close admission again, stop both gracefully and roll back both binaries together.
   The added tables can remain in place. Avoid reverting existing player totals to a pre-update snapshot.

## Behavior

Each server submits actual eligible intervals. A shared hour counts once per tracker.
Playing two different roles for the same hour can earn an hour on each role and one hour overall.
Disjoint intervals add together. Staff adjustments are explicit deltas. Recent interval coverage and
retry receipts use a seven-day deduplication window. A server keeps failed batches in memory for retry
while running. A crash or a database outage during shutdown can lose unflushed time.
Another session sees refreshed totals on its next save for that tracker or on reconnect.

Independent character slots and action bars can save separately. When two sessions edit the same
slot, including its loadout, or the same action bar, the stale session receives a warning.
Copy unsaved edits before reconnecting. Construction favorites merge additions and removals.
This does not recover historical overwrites.

## Verification

The PostgreSQL integration fixture applies the real migrations and writes synthetic test accounts.
Set `CMU_TEST_POSTGRES` to a connection string for a disposable `cmu_integration` database on `127.0.0.1`.
The PostgreSQL fixture skips when this variable is unset.

```sh
dotnet test Content.IntegrationTests/Content.IntegrationTests.csproj --filter 'FullyQualifiedName~CMUSharedSave|FullyQualifiedName~PlayTimeMergeRegressionTest|FullyQualifiedName~ServerDbSqliteTests'
```
