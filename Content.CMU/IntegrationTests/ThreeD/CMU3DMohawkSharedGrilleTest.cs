using System.Linq;
using System.Reflection;
using Content.Client.CMU14.ThreeD.Scene;
using Content.Client.Gameplay;
using Content.IntegrationTests.Fixtures;
using Robust.Client.Graphics;
using Robust.Client.State;
using Robust.Shared.Console;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DMohawkSharedGrilleTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = true, Dirty = true };

    [Test]
    public async Task MidwayVentAndModuleRenderOneGrille()
    {
        var map = await Pair.CreateTestMap();
        var session = ServerSession!;
        var original = session.AttachedEntity;
        EntityUid module = default;
        EntityUid vent = default;
        try
        {
            await Server.WaitPost(() =>
            {
                module = SSpawnAtPosition("CMUMohawkInternalModulePort", map.GridCoords);
                vent = SSpawnAtPosition("CMULifeSupportVent", map.GridCoords);
                var actor = SSpawnAtPosition("CMMobHuman", map.GridCoords.Offset(System.Numerics.Vector2.UnitX));
                Server.PlayerMan.SetAttachedEntity(session, actor);
            });
            await Pair.RunUntilSynced();
            await Client.WaitPost(() => Client.ResolveDependency<IStateManager>().RequestStateChange<GameplayState>());
            await RunTicksSync(1);
            await Client.WaitPost(() => Client.ResolveDependency<IConsoleHost>().ExecuteCommand("cmu3d"));
            await RunTicksSync(30);
            await Client.WaitAssertion(() =>
            {
                var boxes = Snapshot();
                Assert.That(boxes.Count(b => b.Source == ToClientUid(module)), Is.GreaterThan(0));
                Assert.That(boxes.Any(b => b.Source == ToClientUid(vent)), Is.False);
            });
            await Server.WaitPost(() => SEntMan.DeleteEntity(module));
            await Pair.RunUntilSynced();
            await RunTicksSync(30);
            await Client.WaitAssertion(() => Assert.That(Snapshot().Any(b => b.Source == ToClientUid(vent)), Is.True));
        }
        finally
        {
            await Client.WaitPost(() => Client.System<CMU3DLiveSceneSystem>().Close());
            await Server.WaitPost(() => Server.PlayerMan.SetAttachedEntity(session, original));
        }
    }

    private IReadOnlyList<CMU3DSceneBox> Snapshot()
    {
        Client.System<CMU3DLiveSceneSystem>().FrameUpdate(1);
        var view = Client.ResolveDependency<IEyeManager>().MainViewport;
        Assert.That(view, Is.TypeOf<CMU3DSceneControl>());
        var field = typeof(CMU3DSceneControl).GetField("_encoding", BindingFlags.NonPublic | BindingFlags.Instance)!;
        return ((CMU3DSceneEncoding) field.GetValue(view)!).Boxes;
    }
}
