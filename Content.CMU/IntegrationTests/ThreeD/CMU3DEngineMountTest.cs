using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Content.Shared._RMC14.Dropship.Utility.Components;
using Robust.Client.GameObjects;
using Robust.Shared.Containers;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DEngineMountTest : GameTest
{
    [Test]
    public async Task EmptySocketYieldsToSlotAndAppearance()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var scene = Client.System<CMU3DLiveSceneSystem>();
            const string prototype = "RMCEngineAttachmentPoint";
            var point = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var match = catalog.Resolve(prototype)!.Value;
                Assert.That(match.Exact, Is.True);
                var sprite = CEntMan.GetComponent<SpriteComponent>(point);
                bool Empty() => scene.HullMountEmpty(point, sprite, match.Model);
                Assert.That(Empty(), Is.True);
                var containers = Client.System<SharedContainerSystem>();
                var slot = containers.EnsureContainer<ContainerSlot>(point, "rmc_dropship_engine_point_container");
                var item = CEntMan.Spawn(null, MapCoordinates.Nullspace);
                try
                {
                    Assert.That(containers.Insert(item, slot), Is.True);
                    Assert.That(Empty(), Is.False);
                }
                finally
                {
                    CEntMan.DeleteEntity(item);
                }
                Assert.That(Empty(), Is.True, $"Item exists {CEntMan.EntityExists(item)}, slot count {slot.Count}, detached {slot.PvsDetachedEntities.Count}");
                var appearance = Client.System<AppearanceSystem>();
                // The empty notification arrives before the stock visualizer changes layers.
                appearance.SetData(point, DropshipUtilityVisuals.Sprite, "");
                appearance.SetData(point, DropshipUtilityVisuals.State, "");
                Assert.That(Empty(), Is.True);
                appearance.OnChangeData(point, sprite);
                Assert.That(Empty(), Is.True);
                appearance.SetData(point, DropshipUtilityVisuals.State, "fuel_base");
                Assert.That(Empty(), Is.False);
                appearance.SetData(point, DropshipUtilityVisuals.State, "");
                appearance.SetData(point, DropshipUtilityVisuals.Sprite, "_RMC14/Objects/dropship_attachments.rsi");
                Assert.That(Empty(), Is.False);
                appearance.SetData(point, DropshipUtilityVisuals.State, "fuel_base");
                appearance.OnChangeData(point, sprite);
                Assert.That(Empty(), Is.False);
                appearance.SetData(point, DropshipUtilityVisuals.Sprite, "");
                appearance.SetData(point, DropshipUtilityVisuals.State, "");
                Assert.That(Empty(), Is.False, "The old attachment layer is still visible");
                appearance.OnChangeData(point, sprite);
                Assert.That(Empty(), Is.True, "The original base layer has returned");
            }
            finally
            {
                CEntMan.DeleteEntity(point);
            }
        });
    }
}
