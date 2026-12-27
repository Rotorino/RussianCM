using System.Linq;
using Content.Client.CMU14.ThreeD;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.UserInterface;
using Robust.Client.UserInterface.Controls;
using Robust.Shared.Input;
using Robust.Shared.Map;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DWorkbenchPickerTest : GameTest
{
    [Test]
    public async Task SearchAndSelectFromTheFullLibrary()
    {
        var preview = Client.System<CMU3DPreviewSystem>();
        await Client.WaitPost(() => preview.Open());
        try
        {
            var window = Client.ResolveDependency<IUserInterfaceManager>().WindowRoot.Children
                .OfType<CMU3DPreviewWindow>().Single();
            var button = window.FindControl<Button>("Models");
            var click = new ScreenCoordinates(button.GlobalPixelPosition + button.PixelSize / 2, button.Root!.Window!.Id);
            foreach (var state in new[] { BoundKeyState.Down, BoundKeyState.Up })
                await Client.DoGuiEvent(button, new GUIBoundKeyEventArgs(EngineKeyFunctions.UIClick,
                    state, click, true, button.Size / 2, button.PixelSize / 2));

            await Client.WaitAssertion(() =>
            {
                var popup = button.Root!.ModalRoot.Children.OfType<Popup>().Single(p => p.Visible);
                var controls = popup.Children.OfType<PanelContainer>().Single().Children.OfType<BoxContainer>().Single();
                var search = controls.Children.OfType<LineEdit>().Single();
                var list = controls.Children.OfType<ItemList>().Single();
                var models = CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>().ToArray();
                Assert.That(list.Count, Is.EqualTo(models.Length));
                search.SetText("no such model in the workbench", invokeEvent: true);
                Assert.That(list.Count, Is.Zero);
                var target = models.First(model => model.EquipmentOnly);
                search.SetText(target.ID.ToLowerInvariant(), invokeEvent: true);
                list.First(item => item.Text == target.Label).Selected = true;
                Assert.That(button.Text, Is.EqualTo(target.Label));
                Assert.That(popup.Visible, Is.False);
            });
        }
        finally
        {
            await Client.WaitPost(preview.Close);
        }
    }
}
