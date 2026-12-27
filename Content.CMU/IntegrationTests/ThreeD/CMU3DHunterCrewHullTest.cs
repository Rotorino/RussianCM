using System.Linq;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.Client.Gameplay;
using Content.IntegrationTests.Fixtures;
using Robust.Client.Graphics;
using Robust.Client.State;
using Robust.Shared.Console;
using Robust.Shared.EntitySerialization;
using Robust.Shared.EntitySerialization.Systems;
using Robust.Shared.Utility;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DHunterCrewHullTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = true, Dirty = true };

    [TestCase("huntership","CrewSouthOffsetNeg2x32",20.5f,55.5f)]
    [TestCase("huntership","SmallmonitorSouthOffset0x23",54.5f,71.5f)]
    [TestCase("huntership_lower","CrewSouthOffset26x27",72.5f,61.5f)]
    public async Task SavedMonitorMeetsItsCabinWall(string save,string variant,float hx,float hy)
    {
        var session = ServerSession!;
        var previous = session.AttachedEntity;
        EntityUid root = default;
        NetEntity monitor = default;
        NetEntity hull = default;
        NetEntity terminal = default;
        CMU3DModelLibrary.Lease? library = null;
        try
        {
            await Server.WaitAssertion(() =>
            {
                Assert.That(Server.System<MapLoaderSystem>().TryLoadMap(new ResPath($"/Maps/CMU14/Ships/HunterShip/{save}.yml"),
                    out var map,out _,DeserializationOptions.Default with { InitializeMaps = true }));
                root = map!.Value.Owner;
                EntityUid grid = default;
                var entities = SEntMan.AllEntityQueryEnumerator<MetaDataComponent, TransformComponent>();
                while (entities.MoveNext(out var uid,out var meta,out var transform))
                {
                    if (transform.MapUid != root || meta.EntityPrototype?.ID is not { } id)
                        continue;
                    if (id == "CMUHunterShipPlacedComputerCrewMonitoring" + variant)
                    {
                        monitor = SEntMan.GetNetEntity(uid);
                        grid = transform.ParentUid;
                    }
                    if (transform.LocalPosition == new Vector2(hx,hy) &&
                        id.StartsWith("CMUHunterShipWallTurfClosedWallHuntership",StringComparison.Ordinal))
                        hull = SEntMan.GetNetEntity(uid);
                    if (variant == "CrewSouthOffset26x27" && transform.LocalPosition == new Vector2(hx-1,hy-1) &&
                        id == "CMUHunterShipPlacedCMUYautjaHunterShuttleSupplyTerminalSouthOffset7x27")
                        terminal = SEntMan.GetNetEntity(uid);
                }
                Assert.That(monitor, Is.Not.EqualTo(default(NetEntity)));
                Assert.That(hull, Is.Not.EqualTo(default(NetEntity)));
                Server.PlayerMan.SetAttachedEntity(session, SSpawnAtPosition("MobHuman",
                    new EntityCoordinates(grid,new Vector2(hx,hy-2))));
            });
            await RunTicksSync(10);
            await Pair.RunUntilSynced();
            await Client.WaitPost(() => Client.ResolveDependency<IStateManager>().RequestStateChange<GameplayState>());
            await RunTicksSync(1);
            await Client.WaitPost(() => Client.ResolveDependency<IConsoleHost>().ExecuteCommand("cmu3d"));
            await Client.WaitPost(() => library = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld());
            await Client.WaitAssertion(() =>
            {
                CMU3DHunterMortuaryTest.FinishViewportRefresh(Client.System<CMU3DLiveSceneSystem>());
                var view = (CMU3DSceneControl)Client.ResolveDependency<IEyeManager>().MainViewport!;
                var snapshot = CMU3DLiveSceneTest.Snapshot(view);
                var panel = snapshot.Where(b => b.Source == CEntMan.GetEntity(monitor)).ToArray();
                var wall = snapshot.Where(b => b.Source == CEntMan.GetEntity(hull)).ToArray();
                Assert.That(panel.Any(b => b.Unshaded && b.SurfaceIndex != 0));
                Assert.That(wall, Is.Not.Empty);
                var contacts = 0;
                foreach (var part in panel)
                foreach (var shell in wall)
                {
                    var overlap = part.HalfSize + shell.HalfSize - Vector3.Abs(part.Center - shell.Center);
                    if (overlap.X <= .00001f || overlap.Z <= .00001f)
                        continue;
                    Assert.That(overlap.Y, Is.LessThanOrEqualTo(.00001f));
                    if (MathF.Abs(overlap.Y) <= .00001f)
                        contacts++;
                }
                Assert.That(contacts, Is.GreaterThan(0));
                if (variant == "CrewSouthOffset26x27")
                {
                    Assert.That(terminal, Is.Not.EqualTo(default(NetEntity)));
                    var terminalParts = snapshot.Where(b => b.Source == CEntMan.GetEntity(terminal)).ToArray();
                    var seam = false;
                    foreach (var lip in panel)
                    foreach (var trim in terminalParts)
                    {
                        var overlap = lip.HalfSize + trim.HalfSize - Vector3.Abs(lip.Center - trim.Center);
                        if (overlap.X <= .00001f || overlap.Z <= .00001f)
                            continue;
                        Assert.That(overlap.Y, Is.LessThanOrEqualTo(.00001f));
                        seam |= MathF.Abs(overlap.Y) <= .00001f;
                    }
                    Assert.That(seam, Is.True);
                }
            });
        }
        finally
        {
            await Client.WaitPost(() =>
            {
                Client.System<CMU3DLiveSceneSystem>().Close();
                library?.Dispose();
            });
            await Server.WaitPost(() => Server.PlayerMan.SetAttachedEntity(session, previous));
            if (root.IsValid())
                await Pair.DeleteEntityTreeLeafFirst(root);
        }
    }
}
