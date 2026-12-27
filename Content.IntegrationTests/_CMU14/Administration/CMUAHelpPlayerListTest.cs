using System.Linq;
using Content.Client.Administration.UI.CustomControls;
using Content.Client.UserInterface.Controls;
using Content.Client.UserInterface.Systems.Bwoink;
using Content.IntegrationTests.Fixtures;
using Robust.Client.UserInterface;
using Robust.Shared.Timing;

namespace Content.IntegrationTests._CMU14.Administration;

[TestFixture, NonParallelizable]
public sealed class CMUAHelpPlayerListTest : GameTest
{
    [Test]
    public async Task PlayerRowsAppearWithoutResizingAfterClosedWindowUpdate()
    {
        var player = ServerSession!.UserId;
        await Client.WaitAssertion(() =>
        {
            var ui = Client.ResolveDependency<IUserInterfaceManager>();
            var frame = ui.GetType().GetMethod("FrameUpdate")!.CreateDelegate<Action<FrameEventArgs>>(ui);
            var controller = ui.GetUIController<AHelpUIController>();

            void UpdateUi()
            {
                for (var i = 0; i < 4; i++)
                    frame(new FrameEventArgs(1f / 60));
            }

            controller.Open();
            Assert.That(controller.UIHelper, Is.TypeOf<AdminAHelpUIHandler>());
            var admin = (AdminAHelpUIHandler) controller.UIHelper!;
            var list = admin.Control!.ChannelSelector.PlayerListContainer;

            void AssertPlayerVisible(string stage)
            {
                Assert.That(list.Data, Is.Not.Empty, stage);
                var row = list.Children.OfType<ListContainerButton>().FirstOrDefault();
                Assert.That(row, Is.Not.Null, stage);
                Assert.That(row!.Data, Is.EqualTo(list.Data[0]), stage);
                var entry = row.Children.OfType<PlayerListEntry>().Single();
                Assert.That(entry.VisibleInTree, Is.True, stage);
                Assert.That(entry.Height, Is.Positive, stage);
                Assert.That(entry.Width, Is.Positive, stage);
            }

            try
            {
                UpdateUi();
                AssertPlayerVisible("First open");
                var size = admin.Window!.Size;

                admin.Close();
                admin.Control.OnBwoink(player);
                // Process the pending layout while the window is outside the UI tree.
                UpdateUi();

                controller.Open();
                UpdateUi();
                Assert.That(admin.Window.Size, Is.EqualTo(size));
                AssertPlayerVisible("Reopen after a message");
            }
            finally
            {
                admin.Close();
            }
        });
    }
}
