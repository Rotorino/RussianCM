using System.Linq;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.Atmos.Piping;
using Content.Shared.Atmos.Piping.Unary.Visuals;
using Content.Shared.Atmos.Visuals;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.SubFloor;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DAirScrubberTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected=true, Dirty=true };

    [Test]
    public async Task IntakeFollowsSubfloorAndScrubberVisualizers()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease=Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog=new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(),_=>null);
            var model=catalog.Resolve("CMVentScrubber")!.Value.Model;
            var scene=Client.System<CMU3DLiveSceneSystem>();
            var appearance=Client.System<AppearanceSystem>();
            var uid=CEntMan.Spawn("CMVentScrubber",MapCoordinates.Nullspace);
            try
            {
                var sprite=CEntMan.GetComponent<SpriteComponent>(uid);
                appearance.SetData(uid,PipeColorVisuals.Color,Color.Blue);
                foreach (var covered in new[] {true,false,true})
                foreach (var (state,pose) in new[] {(ScrubberState.Off,"off"),(ScrubberState.Scrub,"on"),
                             (ScrubberState.WideScrub,"on"),(ScrubberState.Siphon,"in"),(ScrubberState.Welded,"welded")})
                {
                    appearance.SetData(uid,SubFloorVisuals.Covered,covered);
                    appearance.SetData(uid,ScrubberVisuals.State,state);
                    appearance.OnChangeData(uid,sprite);
                    Assert.That(scene.TryAirScrubber(catalog,uid,sprite,model,MathF.PI/2,out var parts,out var key),Is.True);
                    Assert.That(key,Does.StartWith(pose+":"));
                    var pipes=parts.Where(p=>p.Label.StartsWith("Connector")).ToArray();
                    Assert.That(pipes.Length>0,Is.EqualTo(!covered));
                    Assert.That(pipes.All(p=>p.Color.R==0 && p.Color.G==0),Is.True);
                }
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }

    [Test]
    public async Task VentPumpFollowsItsDirectionalLayerAndPowerState()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease=Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog=new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(),_=>null);
            var scene=Client.System<CMU3DLiveSceneSystem>();
            var appearance=Client.System<AppearanceSystem>();
            var uid=CEntMan.Spawn("CMVentPump",MapCoordinates.Nullspace);
            try
            {
                var sprite=CEntMan.GetComponent<SpriteComponent>(uid);
                foreach (var turn in new[]{0,1,2,3})
                {
                    var yaw=turn*MathF.PI/2;
                    var model=catalog.WithDirection(catalog.Resolve("CMVentPump"),yaw)!.Value.Model;
                    foreach (var (state,pose) in new[] {(VentPumpState.Lockout,"off"),(VentPumpState.In,"in"),
                                 (VentPumpState.Out,"on"),(VentPumpState.Welded,"welded")})
                    {
                        appearance.SetData(uid,SubFloorVisuals.Covered,false);
                        appearance.SetData(uid,VentPumpVisuals.State,state);
                        appearance.OnChangeData(uid,sprite);
                        Assert.That(scene.TryAirScrubber(catalog,uid,sprite,model,yaw,out var parts,out var key),Is.True);
                        Assert.That(key,Does.StartWith(pose+":"));
                        Assert.That(parts.Any(p=>p.Label.StartsWith("Connector")),Is.True);
                    }
                }
            }
            finally
            {
                CEntMan.DeleteEntity(uid);
            }
        });
    }
}
