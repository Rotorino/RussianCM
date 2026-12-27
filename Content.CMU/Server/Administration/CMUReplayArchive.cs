using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Content.Shared.Administration.Logs;
using Content.Shared.CCVar;
using Microsoft.Data.Sqlite;
using Robust.Shared.ContentPack;

namespace Content.Server.Administration.Logs;

public sealed partial class CMUIncidentSceneSystem
{
    [Dependency] private IResourceManager _resources = default!;
    private ReplayStorage _storage = default!;
    private List<TerrainChange> _changedTerrain = new();
    private readonly Dictionary<int, RestingItem> _changedPlacements = new();
    private int _savedOutfits;
    private int _savedPortraits;

    private void InitializeArchive()
    {
        _storage = new ReplayStorage(_resources.UserData.RootDir,
            _config.GetCVar(CCVars.CMUReplayRetentionDays), _config.GetCVar(CCVars.CMUReplayArchiveGB) * 1_000_000_000L);
    }

    internal sealed partial class ReplayWorld
    {
        internal readonly List<CMUSceneGear[]> Outfits = new();
        internal readonly List<CMUSceneActor> Portraits = new();
    }

    internal sealed record TerrainChange(Region Region, DateTime At, CMUIncidentScene Scene);
    internal sealed record Appearance(CMUSceneGear[][] Outfits, CMUSceneActor[] Portraits);
    internal sealed record WorldInfo(DateTime GroundStart, int Placements, Dictionary<int, List<LevelState>> Levels);
    internal sealed record Recording(MotionFrame[] Frames, List<TerrainChange> Terrain,
        RestingItem[] Items, Appearance Changes, WorldInfo Info);

    // Capture only the changes since the last page. Jobs never touch the live dictionaries.
    private void FlushPage(bool final)
    {
        var page = new Recording(_history.ToArray(), _changedTerrain,
            _changedPlacements.Values.Select(item => item with { }).ToArray(),
            new(Outfits.GetRange(_savedOutfits, Outfits.Count - _savedOutfits).ToArray(),
                Portraits.GetRange(_savedPortraits, Portraits.Count - _savedPortraits).ToArray()),
            new(_world.GroundStart, _world.Placements, _world.Levels.ToDictionary(p => p.Key, p => p.Value.ToList())));
        _lastFlushed = final || _history.Count == 0 ? default : _history[^1].At;
        _history.Clear();
        _changedTerrain = new();
        _changedPlacements.Clear();
        _savedOutfits = final ? 0 : Outfits.Count;
        _savedPortraits = final ? 0 : Portraits.Count;
        _storage.Save(_historyRound, page, final);
    }

    internal Task<ReplayWorld> WorldAt(int round, CMULogPoint origin, CMULogPoint? camera, CancellationToken token) =>
        round == _historyRound ? Task.FromResult(_world) : _storage.World(round, origin, camera, token);

    // A round is a self-contained server-side SQLite file. Each page and its referenced
    // assets commit together. An interrupted write leaves the previous pages readable.
    internal sealed class ReplayStorage : IDisposable
    {
        private static readonly JsonSerializerOptions Options = new() { IncludeFields = true };
        private readonly string _directory;
        private readonly int _days;
        private readonly long _budget;
        private readonly bool _temporary;
        private readonly bool _retain;
        private int _failedRound;
        private Task _writes = Task.CompletedTask;

        internal ReplayStorage(string? root, int days, long budgetBytes)
        {
            _retain = days > 0 && budgetBytes > 0;
            _temporary = root == null || !_retain;
            _directory = _temporary
                ? Path.Combine(Path.GetTempPath(), Path.GetRandomFileName())
                : Path.Combine(root!, "cmu-replays", "v1");
            _days = Math.Clamp(days, 0, 36500);
            _budget = budgetBytes;
            Cleanup(0);
        }

        internal void Cleanup(int active)
        {
            if (!_temporary)
                Enqueue(() => Prune(active));
        }

        private string RoundFile(int round) => Path.Combine(_directory, $"round-{round}.sqlite");

        private static byte[] Pack<T>(T value)
        {
            using var bytes = new MemoryStream();
            using (var zip = new DeflateStream(bytes, CompressionLevel.Fastest, true))
                JsonSerializer.Serialize(zip, value, Options);
            return bytes.ToArray();
        }

        private static T Unpack<T>(byte[] data)
        {
            using var bytes = new MemoryStream(data, false);
            using var zip = new DeflateStream(bytes, CompressionMode.Decompress);
            return JsonSerializer.Deserialize<T>(zip, Options) ?? throw new InvalidDataException("Empty replay block");
        }

        // Serialize writes across round transitions. The game thread only waits on shutdown.
        private void Enqueue(Action work)
        {
            var previous = _writes;
            _writes = Task.Run(async () =>
            {
                await previous.ConfigureAwait(false);
                try
                {
                    work();
                }
                catch (Exception e)
                {
                    Logger.GetSawmill("admin.logs").Error($"Cannot store mini replay. Event logs are unaffected. {e.Message}");
                }
            });
        }

        internal void Save(int round, Recording page, bool final)
        {
            if (round <= 0)
                return;
            Enqueue(() =>
            {
                if (final && !_retain)
                {
                    File.Delete(RoundFile(round));
                    return;
                }

                // A missing appearance block would shift every later outfit and portrait index.
                // Keep earlier pages usable and stop this round on the first failed transaction.
                if (_failedRound == round)
                    return;
                try
                {
                    if (OperatingSystem.IsWindows())
                        Directory.CreateDirectory(_directory);
                    else
                        Directory.CreateDirectory(_directory, UnixFileMode.UserRead | UnixFileMode.UserWrite | UnixFileMode.UserExecute);
                    Write(round, page);
                }
                catch
                {
                    _failedRound = round;
                    throw;
                }
                if (!_temporary)
                    Prune(final ? 0 : round);
            });
        }

        private void Prune(int active)
        {
            if (!Directory.Exists(_directory))
                return;
            var files = new DirectoryInfo(_directory).EnumerateFiles("round-*.sqlite")
                .Where(f => int.TryParse(Path.GetFileNameWithoutExtension(f.Name).AsSpan(6), out var id) &&
                    id > 0 && f.Name == $"round-{id}.sqlite")
                .OrderBy(f => f.LastWriteTimeUtc).ToArray();
            var total = files.Sum(f => f.Length);
            var cutoff = DateTime.UtcNow.AddDays(-_days);
            foreach (var file in files)
            {
                if (file.FullName == RoundFile(active) || file.LastWriteTimeUtc >= cutoff && total <= _budget)
                    continue;
                var length = file.Length;
                file.Delete();
                total -= length;
            }
        }

        private SqliteConnection Connect(int round, SqliteOpenMode mode) => new(new SqliteConnectionStringBuilder
        {
            DataSource = RoundFile(round),
            Mode = mode,
            Pooling = false,
        }.ToString());

        private void Write(int round, Recording page)
        {
            using var db = Connect(round, SqliteOpenMode.ReadWriteCreate);
            db.Open();
            if (!_temporary)
            {
                // Preserve an oversized round's existing pages rather than dropping its whole recording.
                using var limit = db.CreateCommand();
                limit.CommandText = "PRAGMA page_size";
                var pages = _budget / (long) limit.ExecuteScalar()!;
                limit.CommandText = $"PRAGMA max_page_count = {Math.Clamp(pages, 1, int.MaxValue)}";
                limit.ExecuteNonQuery();
            }
            using var tx = db.BeginTransaction();
            using var cmd = db.CreateCommand();
            cmd.Transaction = tx;
            cmd.CommandText = """
                CREATE TABLE IF NOT EXISTS motion(first INTEGER, last INTEGER, data BLOB);
                CREATE INDEX IF NOT EXISTS time ON motion(first);
                CREATE TABLE IF NOT EXISTS appearance(data BLOB);
                CREATE TABLE IF NOT EXISTS world(id INTEGER PRIMARY KEY, data BLOB);
                CREATE TABLE IF NOT EXISTS terrain(x INTEGER, y INTEGER, map INTEGER, data BLOB);
                CREATE INDEX IF NOT EXISTS rooms ON terrain(x,y,map);
                CREATE TABLE IF NOT EXISTS ground(id INTEGER PRIMARY KEY, x INTEGER, y INTEGER, map INTEGER, data BLOB);
                CREATE INDEX IF NOT EXISTS placements ON ground(x,y,map);
                """;
            cmd.ExecuteNonQuery();
            var data = cmd.Parameters.Add("$data", SqliteType.Blob);
            cmd.CommandText = "INSERT OR REPLACE INTO world VALUES(1, $data)";
            data.Value = Pack(page.Info);
            cmd.ExecuteNonQuery();
            if (page.Changes.Outfits.Length != 0 || page.Changes.Portraits.Length != 0)
            {
                cmd.CommandText = "INSERT INTO appearance VALUES($data)";
                data.Value = Pack(page.Changes);
                cmd.ExecuteNonQuery();
            }
            if (page.Frames.Length > 0)
            {
                cmd.CommandText = "INSERT INTO motion VALUES($first, $last, $data)";
                cmd.Parameters.AddWithValue("$first", page.Frames[0].At.Ticks);
                cmd.Parameters.AddWithValue("$last", page.Frames[^1].At.Ticks);
                data.Value = Pack(page.Frames);
                cmd.ExecuteNonQuery();
            }

            var x = cmd.Parameters.Add("$x", SqliteType.Integer);
            var y = cmd.Parameters.Add("$y", SqliteType.Integer);
            var map = cmd.Parameters.Add("$map", SqliteType.Integer);
            void Place(Region region, byte[] payload)
            {
                x.Value = region.X;
                y.Value = region.Y;
                map.Value = region.Map;
                data.Value = payload;
                cmd.ExecuteNonQuery();
            }

            cmd.CommandText = "INSERT INTO terrain VALUES($x,$y,$map,$data)";
            foreach (var group in page.Terrain.GroupBy(change => change.Region))
                Place(group.Key, Pack(group.ToArray()));

            cmd.CommandText = "INSERT OR REPLACE INTO ground VALUES($id,$x,$y,$map,$data)";
            var id = cmd.Parameters.Add("$id", SqliteType.Integer);
            foreach (var item in page.Items)
            {
                id.Value = item.Id;
                Place(Region.At(item.Map, item.Position.X, item.Position.Y), Pack(item));
            }
            tx.Commit();
        }

        private async Task<T> Read<T>(int round, Func<SqliteConnection, T> load, T empty, CancellationToken token)
        {
            await _writes.WaitAsync(token).ConfigureAwait(false);
            return await Task.Run(() =>
            {
                try
                {
                    if (round <= 0 || !File.Exists(RoundFile(round)))
                        return empty;
                    using var db = Connect(round, SqliteOpenMode.ReadOnly);
                    db.Open();
                    return load(db);
                }
                catch (Exception e) when (e is not OperationCanceledException)
                {
                    Logger.GetSawmill("admin.logs").Warning($"Cannot load mini replay for round {round}. Using event logs. {e.Message}");
                    return empty;
                }
            }, token).ConfigureAwait(false);
        }

        internal Task<MotionFrame[]> Frames(int round, DateTime start, DateTime end, CancellationToken token) =>
            Read(round, db =>
            {
                using var cmd = db.CreateCommand();
                cmd.CommandText = "SELECT data FROM motion WHERE first <= $end AND last >= $start ORDER BY first";
                cmd.Parameters.AddWithValue("$start", start.Ticks);
                cmd.Parameters.AddWithValue("$end", end.Ticks);
                using var rows = cmd.ExecuteReader();
                var frames = new List<MotionFrame>();
                while (rows.Read())
                {
                    token.ThrowIfCancellationRequested();
                    frames.AddRange(Unpack<MotionFrame[]>((byte[]) rows[0]).Where(f => f.At >= start && f.At <= end));
                }
                return frames.ToArray();
            }, Array.Empty<MotionFrame>(), token);

        internal Task<ReplayWorld> World(int round, CMULogPoint origin, CMULogPoint? camera, CancellationToken token) =>
            Read(round, db =>
            {
                using var cmd = db.CreateCommand();
                cmd.CommandText = "SELECT data FROM world WHERE id = 1";
                var info = Unpack<WorldInfo>((byte[]) cmd.ExecuteScalar()!);
                var world = new ReplayWorld { GroundStart = info.GroundStart, Placements = info.Placements };
                foreach (var (map, history) in info.Levels)
                    world.Levels.Add(map, history);
                cmd.CommandText = "SELECT data FROM appearance ORDER BY rowid";
                using (var rows = cmd.ExecuteReader())
                {
                    while (rows.Read())
                    {
                        token.ThrowIfCancellationRequested();
                        var changes = Unpack<Appearance>((byte[]) rows[0]);
                        world.Outfits.AddRange(changes.Outfits);
                        world.Portraits.AddRange(changes.Portraits);
                    }
                }

                // Only fetch rooms near the requested camera and the fallback anchor.
                // Include vertically linked rooms for floor navigation.
                var a = Region.At(origin.Map, origin.X, origin.Y);
                var b = camera is { } p ? Region.At(p.Map, p.X, p.Y) : a;
                cmd.Parameters.AddWithValue("$ax", a.X);
                cmd.Parameters.AddWithValue("$ay", a.Y);
                cmd.Parameters.AddWithValue("$bx", b.X);
                cmd.Parameters.AddWithValue("$by", b.Y);
                const string nearby = """
                     WHERE (x BETWEEN $ax-2 AND $ax+2 AND y BETWEEN $ay-2 AND $ay+2)
                        OR (x BETWEEN $bx-2 AND $bx+2 AND y BETWEEN $by-2 AND $by+2)
                    """;
                cmd.CommandText = "SELECT data FROM terrain " + nearby + " ORDER BY rowid";
                using (var rows = cmd.ExecuteReader())
                {
                    while (rows.Read())
                    {
                        token.ThrowIfCancellationRequested();
                        foreach (var change in Unpack<TerrainChange[]>((byte[]) rows[0]))
                        {
                            if (!world.Terrain.TryGetValue(change.Region, out var history))
                                world.Terrain.Add(change.Region, history = new());
                            history.Add((change.At, change.Scene));
                        }
                    }
                }
                cmd.CommandText = "SELECT data FROM ground " + nearby + " ORDER BY id";
                using (var rows = cmd.ExecuteReader())
                {
                    while (rows.Read())
                    {
                        token.ThrowIfCancellationRequested();
                        var item = Unpack<RestingItem>((byte[]) rows[0]);
                        var key = Region.At(item.Map, item.Position.X, item.Position.Y);
                        if (!world.Ground.TryGetValue(key, out var group))
                            world.Ground.Add(key, group = new());
                        group.Add(item);
                    }
                }
                return world;
            }, new ReplayWorld(), token);

        public void Dispose()
        {
            _writes.GetAwaiter().GetResult();
            if (!_temporary || !Directory.Exists(_directory))
                return;
            try
            {
                Directory.Delete(_directory, recursive: true);
            }
            catch (IOException e)
            {
                Logger.GetSawmill("admin.logs").Warning($"Cannot clean up temporary mini replays. {e.Message}");
            }
        }
    }
}
