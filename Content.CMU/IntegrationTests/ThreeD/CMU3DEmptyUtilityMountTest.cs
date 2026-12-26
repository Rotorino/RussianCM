using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared._RMC14.Dropship.AttachmentPoint;
using Content.Shared._RMC14.Dropship.Utility.Components;
using Robust.Client.GameObjects;
using Robust.Shared.Containers;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DEmptyUtilityMountTest : GameTest
{
    [TestCase("RMCUtilityAttachmentPoint")]
    [TestCase("CMUMohawkInternalModulePort")]
    [TestCase("CMUMohawkInternalModuleStarboard")]
    [TestCase("CMUMohawkInternalModuleAft")]
    public async Task NativeAttachmentChangeRevokesSampleBeforeNextRefresh(string prototype)
    {
        await Client.WaitAssertion(() =>
        {
            var point = CEntMan.Spawn(prototype, MapCoordinates.Nullspace);
            try
            {
                var scene = Client.System<CMU3DLiveSceneSystem>();
                var appearance = Client.System<AppearanceSystem>();
                var sprite = CEntMan.GetComponent<SpriteComponent>(point);
                var bases = new HashSet<EntityUid> { point };
                Assert.That(scene.UtilityMountChanged(bases), Is.False, "Initial overlapping empty prints");

                appearance.SetData(point, DropshipUtilityVisuals.Sprite,
                    "_RMC14/Structures/Machines/dropship_attachment_points.rsi");
                Assert.That(scene.UtilityMountChanged(bases), Is.True, "Partial replication before visualizer update");
                appearance.SetData(point, DropshipUtilityVisuals.State, "equip_base_front");
                appearance.OnChangeData(point, sprite);
                Assert.That(sprite[DropshipPointVisualsLayers.AttachmentBase].Visible, Is.False);
                Assert.That(scene.UtilityMountChanged(bases), Is.True, "Installed artwork");

                appearance.SetData(point, DropshipUtilityVisuals.Sprite, "");
                appearance.SetData(point, DropshipUtilityVisuals.State, "");
                Assert.That(scene.UtilityMountChanged(bases), Is.True, "Old installed layers still active");
                appearance.OnChangeData(point, sprite);
                Assert.That(scene.UtilityMountChanged(bases), Is.False, "Empty base restored");

                var containers = Client.System<SharedContainerSystem>();
                var slot = containers.EnsureContainer<ContainerSlot>(point, "rmc_dropship_utility_point_container_slot");
                var item = CEntMan.Spawn(null, MapCoordinates.Nullspace);
                try
                {
                    Assert.That(containers.Insert(item, slot), Is.True);
                    Assert.That(scene.UtilityMountChanged(bases), Is.True, "Occupied before appearance replication");
                }
                finally
                {
                    CEntMan.DeleteEntity(item);
                }
            }
            finally
            {
                CEntMan.DeleteEntity(point);
            }
        });
    }
}
