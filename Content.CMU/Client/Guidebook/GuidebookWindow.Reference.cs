using Content.Shared.Guidebook;
using Robust.Shared.Prototypes;

namespace Content.Client.Guidebook.Controls;

public sealed partial class GuidebookWindow
{
    private GuidebookWindow? _reference;
    private List<ProtoId<GuideEntryPrototype>>? _referenceRoots;
    private ProtoId<GuideEntryPrototype>? _referenceRoot;

    private void OpenCMUReference()
    {
        if (_reference != null)
        {
            _reference.MoveToFront();
            return;
        }

        var copy = new GuidebookWindow();
        _reference = copy;
        copy.PopOutButton.Visible = false;
        copy.OnClose += () =>
        {
            copy.Shutdown();
            _reference = null;
        };
        copy.UpdateGuides(_entries, _referenceRoots, _referenceRoot, Selected);
        copy.OpenCenteredLeft();
        copy.SearchBar.Text = SearchBar.Text;
        copy.Scroll.SetScrollValue(Scroll.GetScrollValue());
    }
}
