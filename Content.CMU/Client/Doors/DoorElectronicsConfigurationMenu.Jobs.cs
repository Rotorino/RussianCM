using System.Linq;
using Content.Shared.Access;
using Content.Shared.Roles;
using Robust.Shared.Prototypes;
using Robust.Shared.Localization;

namespace Content.Client.Doors.Electronics;

public sealed partial class DoorElectronicsConfigurationMenu
{
    private readonly Dictionary<ProtoId<AccessLevelPrototype>, List<string>> _accessJobs = new();

    private void IndexJobAccess(IPrototypeManager prototypes)
    {
        _accessJobs.Clear();
        var loc = IoCManager.Resolve<ILocalizationManager>();
        string? Display(string? key) => !string.IsNullOrWhiteSpace(key) && loc.TryGetString(key, out var text) ? text : key;
        foreach (var job in prototypes.EnumeratePrototypes<JobPrototype>())
        {
            var levels = job.Access.Concat(job.ExtendedAccess).ToHashSet();
            foreach (var group in job.AccessGroups.Concat(job.ExtendedAccessGroups))
            {
                if (prototypes.TryIndex(group, out var access))
                    levels.UnionWith(access.Tags);
            }

            var names = $"{Display(job.Name)}\n{Display(job.SpawnMenuRoleName)}\n{job.RoundRole}\n{job.ID}";
            foreach (var level in levels)
            {
                if (!_accessJobs.TryGetValue(level, out var list))
                    _accessJobs[level] = list = new();
                list.Add(names);
            }
        }
        FilterAccessByJob();
    }

    private void FilterAccessByJob()
    {
        var query = AccessSearch.Text.Trim();
        bool Matches(string? value) => value?.Contains(query, StringComparison.OrdinalIgnoreCase) == true;
        foreach (var (id, button) in _buttonsList.ButtonsList)
            button.Visible = Matches(id.Id) || Matches(button.Text) ||
                             _accessJobs.TryGetValue(id, out var names) && names.Any(Matches);
    }
}
