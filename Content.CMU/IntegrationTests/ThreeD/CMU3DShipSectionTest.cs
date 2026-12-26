using System.Linq;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Server.GameStates;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DShipSectionTest : GameTest
{
    [Test]
    public async Task HullSectionsKeepTheirOriginalRsiAndState()
    {
        var map = await Pair.CreateTestMap();
        var items = new List<(EntityUid Id, NetEntity Net, string Owner)>();
        try
        {
            await Server.WaitAssertion(() =>
            {
                foreach (var owner in new[]
                         {
                             "CMUCharonsCrucibleShuttlePartDropshipLb2x11",
                             "CMUCharonsCrucibleShuttlePartDropshipLb4x1",
                             "CMUCharonsCrucibleShuttlePartDropshipLbTransparent",
                             "CMUCharonsCrucibleShuttlePartDropshipLbTransparent0x8",
                             "CMUCharonsCrucibleShuttlePartDropshipLbTransparent1x0",
                             "CMUCharonsCrucibleShuttlePartDropshipLbTransparent1x1",
                             "CMUCharonsCrucibleShuttlePartDropshipLbTransparent1x12",
                             "CMUCharonsCrucibleShuttlePartDropshipLbTransparent1x2",
                             "CMUCharonsCrucibleShuttlePartDropshipLbTransparent2x0",
                             "CMUCharonsCrucibleShuttlePartDropshipLbTransparent2x1",
                             "CMUCharonsCrucibleShuttlePartDropshipLbTransparent3x15",
                             "CMUCharonsCrucibleShuttlePartDropshipLbTransparent4x10",
                             "CMUCharonsCrucibleShuttlePartDropshipLbTransparent4x15",
                             "CMUCharonsCrucibleShuttlePartDropshipLbTransparent5x15",
                             "CMUCharonsCrucibleShuttlePartDropshipLbTransparent6x0",
                             "CMUCharonsCrucibleShuttlePartDropshipLbTransparent6x1",
                             "CMUCharonsCrucibleShuttlePartDropshipLbTransparent7x0",
                             "CMUCharonsCrucibleShuttlePartDropshipLbTransparent7x1",
                             "CMUCharonsCrucibleShuttlePartDropshipLbTransparent7x12",
                             "CMUCharonsCrucibleShuttlePartDropshipLbTransparent7x2",
                             "CMUCharonsCrucibleShuttlePartDropshipLbTransparent8x0",
                             "CMUCharonsCrucibleShuttlePartDropshipLbTransparent8x3",
                             "CMUCharonsCrucibleShuttlePartDropshipLbTransparent8x8",
                             "CMUWallDropshipRemedy0x4",
                             "CMUWallDropshipRemedy1x11",
                             "CMUWallDropshipRemedy1x4",
                             "CMUWallDropshipRemedy2x12Transparent",
                             "CMUWallDropshipRemedy2x2",
                             "CMUWallDropshipRemedy3x13",
                             "CMUWallDropshipRemedy3x13Transparent",
                             "CMUWallDropshipRemedy3x14Transparent",
                             "CMUWallDropshipRemedy4x14Transparent",
                             "CMUWallDropshipRemedy4x7",
                             "CMUWallDropshipRemedy4x8",
                             "CMUWallDropshipRemedy5x13",
                             "CMUWallDropshipRemedy5x13Transparent",
                             "CMUWallDropshipRemedy5x14Transparent",
                             "CMUWallDropshipRemedy6x2",
                             "CMUWallDropshipRemedy7x3",
                             "CMUWallDropshipRemedy7x4",
                             "CMUWallDropshipRemedy8x4",
                             "RMCWeyaConsole1",
                             "RMCWeyaEngine16",
                             "RMCWeyaEngine17",
                             "RMCWeyaEngine22",
                             "RMCWeyaEngine23",
                             "RMCWeyaEngine26",
                             "RMCWeyaEngine27",
                             "RMCWeyaEngine28",
                             "RMCWeyaEngine29",
                             "RMCWeyaEngine32",
                             "RMCWeyaEngine33",
                             "RMCWeyaEngine40",
                             "RMCWeyaEngine41",
                             "RMCWeyaTailLeft1",
                             "RMCWeyaTailLeft2",
                             "RMCWeyaTailLeft3",
                             "RMCWeyaTailRight4",
                             "RMCWeyaTailRight5",
                             "RMCWeyaTailRight6",
                             "RMCWeyaWallStandard24",
                             "RMCWeyaWallStandard25",
                             "RMCWeyaWallStandard30",
                             "RMCWeyaWallStandard31",
                             "RMCWeyaWallStandard53",
                             "RMCWeyaWallStandard56",
                             "RMCWeyaWallStandard68",
                             "RMCWeyaWallStandard7",
                             "RMCWeyaWallStandard8",
                         })
                {
                    var id = SEntMan.SpawnAttachedTo(owner, map.GridCoords.Offset(new Vector2(3 * (items.Count % 9), 3 * (items.Count / 9))));
                    items.Add((id, SEntMan.GetNetEntity(id), owner));
                    Server.System<PvsOverrideSystem>().AddSessionOverride(id, ServerSession!);
                }
            });
            await Pair.RunTicksSync(15);
            await Pair.RunUntilSynced();
            await Client.WaitAssertion(() =>
            {
                using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
                var sprites = Client.System<SpriteSystem>();
                var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>().ToArray(), _ => null);
                foreach (var item in items)
                {
                    var uid = CEntMan.GetEntity(item.Net);

                    var match = catalog.Resolve(item.Owner)!.Value;
                    Assert.That(match.Exact, Is.True, item.Owner);
                    var sprite = CEntMan.GetComponent<SpriteComponent>(uid);

                    Assert.That(match.Model.ID, Is.EqualTo("CMU3DShipHull" + item.Owner), item.Owner);
                    Assert.That(sprites.TryGetLayer((uid, sprite), 0, out var layer, false), Is.True, item.Owner);
                    Assert.That(layer!.Visible, Is.True, item.Owner);
                    Assert.That(layer.State.Name, Is.EqualTo(match.Model.ReferenceState), item.Owner);
                    var path = ((ISpriteLayer) layer).ActualRsi?.Path.ToString();
                    Assert.That(CMU3DSourceReference.Matches(path, match.Model.ReferenceRsi), Is.True, item.Owner);
                    Assert.That(sprite.AllLayers.Count(other => other.Visible), Is.EqualTo(1), item.Owner);
                }
            });
        }
        finally
        {
            await Server.WaitPost(() =>
            {
                foreach (var item in items)
                    SEntMan.DeleteEntity(item.Id);
            });
        }
    }
}
