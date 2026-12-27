"""Reconcile the stage-55 placement queue with saved ship assemblies and batch reviews."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path

from architecture_hunter_gallery_inventory import GENERATED

SHIP_DIRS = {'Ships','Dropships','Shuttles','Vehicles'}


def read(path):
    return json.loads(path.read_bytes())


def main(audit,master=None):
    stage=read(GENERATED/'stage55-remaining-models.json')
    expected=Counter({ref:n for source in stage['remainingBySource'] for family in source['spriteFamilies']
                      for ref,n in family['byPrototype'].items()})
    seeded={(path,uid) for path,uid,*_ in read(audit/'map7611-seed0-all-random-expectations.json')}
    placements={}
    paths=set()
    for file in sorted((audit/'stage55-strict-queue').glob('*.json')):
        variant=read(file)
        paths.update(variant['levels'].values())
        for level,uid,ref,reason,detail,_ in variant['rejected']:
            path=variant['levels'][str(level)]
            key=path,uid
            if key in seeded:continue
            value=(ref,reason,detail)
            assert placements.setdefault(key,value)==value,key
    assert len(paths)==stage['distinctSaves'] and Counter(ref for ref,_,_ in placements.values())==expected
    inventory=read(GENERATED/'architecture-hunter-gallery-inventory.json')
    displays={(row['path'],row['uid']) for row in inventory['mounts']}
    rack_items={(r['path'],e['uid']) for r in inventory['racks'] if r['prototype'].endswith('CMRackRackSouth') for e in r['sameCell']}
    reviews={}
    stasis = read(GENERATED/'stage59-stasis-bag-master-review.json')
    sites = read(GENERATED/'stasis-bag-placement-review.json')['sites']
    assert len(sites) == stasis['placements'] and stasis['ownArtDifferences'] == 0
    assert stasis['exportChecks'] == 2 * len(sites)
    assert all(f['intersections'] == f['depthTies'] == 0 for f in stasis['neighborFindings'])
    master_maps = read(GENERATED/'stage60-strict-placement-review.json')['savedMaps']
    assert all(master_maps[path]['sourceSha256'] == digest for path,digest in stasis['sourceMaps'].items())
    for site in sites:
        key = site['path'], site['uid']
        if key in placements:
            assert placements[key][0] == site['prototype'] and not site['penetratingNeighbors']
            assert site['model'] in stasis['modelHashes'] and site['path'] in stasis['sourceMaps']
            reviews[key] = 'Stasis bag; reviewed by master at stage 59'
    calendars = read(GENERATED/'calendar-wall-placement-review.json')
    assert not calendars['wholeModeDifferences']
    assert set(calendars['connectedFirstPerson']['cases'].values()) == {'Passed'}
    for path, sites in calendars['placements'].items():
        assert master_maps[path]['sourceSha256'] == calendars['input'][path]['sourceSha256']
        for uid, site in sites.items():
            key = path, int(uid)
            if key in placements:
                assert placements[key][0] == site['prototype'] and key not in reviews
                assert site['wallIntersects'] == site['wallInFront'] == 0
                assert site['painted'] == site['contactWithinOneSpritePixel']
                reviews[key] = 'Wall calendar; integrated wall and printed face reviewed'
    for batch in ('hunter-gallery-trophies','hunter-shelf-equipment','hunter-ancient-coffins','hunter-rack-raised-deck','hunter-throne-skull',
                  'hunter-mortuary-states','hunter-mortuary-displays','hunter-table-terminals','hunter-reactor-desk',
                  'hunter-screen-groups','hunter-wall-screens','hunter-shuttle-desks','hunter-shuttle-flight','hunter-shuttle-lockdown',
                  'hunter-shuttle-health'):
        result=read(GENERATED/f'architecture-{batch}-review.json')
        if batch in ('hunter-screen-groups','hunter-shuttle-desks','hunter-shuttle-flight','hunter-shuttle-lockdown',
                     'hunter-shuttle-health') and result.get('connectedViewport',{}).get('result')!='Passed':
            continue
        for r in result['placements']:
            if r['mode']!='region' or r.get('stage','saved')!='saved':continue
            if batch=='hunter-shelf-equipment' and (r['intersections'] or not r['rootedOnRack']):continue
            path=r.get('path') or result.get('path') or 'Content.CMU/Resources/Maps/CMU14/Ships/HunterShip/huntership_lower.yml'
            if batch in ('hunter-mortuary-states','hunter-mortuary-displays','hunter-table-terminals','hunter-reactor-desk'):
                assert (path,r['uid']) in placements
            reviews[path,r['uid']]=batch
        if batch=='hunter-screen-groups':
            for held in result.get('furnishedHolds',[]):
                if held['mode']=='region':
                    key=held['path'],held['uid']
                    assert reviews[key]==batch
                    reviews[key]='Hunter screen; furnished window fit open'
    banks = read(GENERATED/'architecture-hunter-loadout-banks-review.json')
    medical = read(GENERATED/'architecture-hunter-medical-assemblies.json')
    medical_pairs = read(GENERATED/'architecture-hunter-medical-pairs-review.json')
    if medical_pairs.get('connectedViewport', {}).get('result') == 'Passed':
        for row in medical_pairs['placements']:
            if row['mode'] != 'region':
                continue
            key = row['path'], row['uid']
            assert key in placements and key not in reviews
            reviews[key] = ('Hunter medical pair; neighboring fixture fit open'
                            if row['neighborsOutsideReview'] else 'hunter-medical-pairs')
    for row in medical['bedLinen']:
        key = row['path'], row['sheet']
        assert key in placements and key not in reviews
        reviews[key] = 'Hunter bed linen; displayed fit open'
    beds = read(GENERATED/'architecture-hunter-beds-review.json')
    if beds.get('connectedViewport', {}).get('result') == 'Passed':
        for row in beds['placements']:
            if row['mode'] != 'region':
                continue
            assert not row['neighboringEnvelopeFindings']
            bed, sheet = (row['path'],row['bed']), (row['path'],row['sheet'])
            assert bed in placements and bed not in reviews
            assert reviews[sheet] == 'Hunter bed linen; displayed fit open'
            batch = 'Hunter dressed bed; other saved neighbors open' if row['otherNeighbors'] else 'hunter-dressed-beds'
            reviews[bed] = reviews[sheet] = batch
    offset_beds = read(GENERATED/'architecture-hunter-offset-beds-review.json')
    if offset_beds.get('connectedViewport', {}).get('result') == 'Passed':
        for row in offset_beds['placements']:
            if row['mode'] != 'region':
                continue
            key = row['path'], row['uid']
            assert key in placements and key not in reviews and not row['envelopeFindings']
            reviews[key] = ('Hunter offset bed; neighboring fixture fit open'
                            if row['otherVisualNeighbors'] else 'hunter-offset-beds')
    chambers = read(GENERATED/'architecture-hunter-hypersleep-review.json')
    if chambers.get('connectedViewport', {}).get('result') == 'Passed':
        for row in chambers['placements']:
            if row['mode'] != 'region':
                continue
            key = row['path'], row['uid']
            assert key in placements and key not in reviews
            holds = []
            overlaps = {int(uid) for frame in row['frames'] for uid in frame['overlappingEnvelopes']}
            decals = {e['decal'] for e in chambers['floorPaintOrder'] if e['chamber'] == row['uid']}
            assert decals.issubset(overlaps)
            if decals:
                holds.append('floor decal overlap')
            if overlaps - decals:
                holds.append('furnished mesh overlap')
            if row['otherVisualNeighbors']:
                holds.append('neighboring fixture fit')
            reviews[key] = 'Hunter hypersleep; '+' and '.join(holds)+' open' if holds else 'hunter-hypersleep'
    crew_tables = read(GENERATED/'architecture-hunter-crew-tables-review.json')
    if crew_tables.get('connectedViewport', {}).get('result') == 'Passed':
        for row in crew_tables['placements']:
            if row['mode'] != 'region':
                continue
            key = row['path'],row['uid']
            assert key in placements and key not in reviews and sum(row['support'].values())==84
            reviews[key] = ('Hunter table crew monitor; neighboring fixture fit open'
                            if row['otherNeighbors'] else 'hunter-crew-tables')
    crew_hulls = read(GENERATED/'architecture-hunter-crew-hulls-review.json')
    if crew_hulls.get('connectedViewport', {}).get('result') == 'Passed':
        for row in crew_hulls['placements']:
            if row['mode'] != 'region':
                continue
            key = row['path'],row['uid']
            assert key in placements and key not in reviews and row['padContacts']==40 and not row['solidFindings']
            if row['outsidePastHull']:
                assert row['sharedBezel']['contactPixels']==row['outsidePastHull']
            reviews[key] = ('Hunter hull crew monitor; neighboring fixture fit open'
                            if row['otherNeighbors'] else 'hunter-crew-hulls')
    for family,proof,prefix,count,sites in (
        ('empty-fridges','empty-cabinets','EmptyCabinetsFollowTheirOwnDoors',2,2),
        ('empty-closets','empty-cabinets','EmptyCabinetsFollowTheirOwnDoors',2,1),
        ('pod-controls','pod-controls','PodControlsFollowSavedHull',4,8),
        ('bar','bar','SavedHunterBarEquipment',2,14),
        ('bar-props','bar-props','SavedHunterBarProps',3,50),
        ('settings','settings','SavedHunterTableSettings',3,56),
        ('tanks','tanks','SavedHunterTankGauges',3,12),
        ('appliance','appliance','SavedHunterAppliances',3,15),
        ('freight','freight','SavedHunterFreightDisplays',2,32),
        ('infirmary','infirmary','SavedHunterInfirmaryEquipment',2,5),
        ('library','library','SavedHunterLibraryDisplays',1,5),
        ('trays','trays','SavedHunterGrowingTrays',2,9),
        ('kitchen','kitchen','SavedHunterKitchenDisplays',2,21),
        ('sinks','sinks','SavedHunterBasinMounts',2,3),
        ('showers','showers','SavedHunterShowerMounts',1,7),
        ('burial-cases','burial-cases','BurialCasesFollowTheirOwnDoors',1,7),
        ('cold-storage','cold-storage','DoubleCabinetsFollowTheirOwnDoors',1,4),
        ('bedrolls','freight','SavedHunterFreightDisplays',2,6),
    ):
        marker=GENERATED/f'architecture-hunter-{proof}-connected.json'
        if not marker.exists():
            continue
        cases=read(marker)['cases']
        assert sum(k.startswith(prefix+'(') and v=='Passed' for k,v in cases.items())==count
        rows=read(GENERATED/f'architecture-hunter-{family}-review.json')['placements']
        if family=='bedrolls':
            rows=[r for r in rows if r['uid']!=101802]
        if family=='settings':
            rows=[r for r in rows if r['primary']]
        selected=set()
        for row in rows:
            key=row['path'],row['uid']
            assert key in placements and key not in reviews
            if family in ('settings','bar-props','bedrolls','showers','sinks'):
                assert row['contacts']
            elif family=='freight':
                if row['uid']==101802:
                    assert row['contacts']['101916']>0 and row['bottom']==.8145
                elif row['uid']>200851:
                    assert row['contacts']
            elif family in ('appliance','tanks','trays','kitchen','library','infirmary'):
                assert all(gap>=-1e-6 for gap in row['gaps'].values())
            elif family=='bar':
                assert row['contacts'] or row['uid'] in (204426,204427,303162,303163)
            elif family=='pod-controls':
                assert row['gaps'][str(row['wall'])]==0
            else:
                assert not row['envelopeFindings']
                if family in ('empty-fridges','cold-storage') or (family=='burial-cases' and 204140<=row['uid']<=204144):
                    assert list(row['grate'].values())==[row['footSamples']]
            selected.add(key)
        assert len(selected)==sites
        for row in rows:
            reviews[row['path'],row['uid']]='hunter-'+family+(' with unexported neighbors' if row.get('missing') or row.get('otherNeighbors') else '')
    for family,proof,prefix,count,sites in (
        ('mohawk-station-seats','mohawk-stations','SavedMohawkStations',6,8),
        ('mohawk-stations','mohawk-stations','SavedMohawkStations',6,28),
        ('mohawk-flight-deck','mohawk-stations','SavedMohawkStations',6,24),
        ('mohawk-maps','mohawk-stations','SavedMohawkStations',6,8),
        ('mohawk-medical','mohawk-stations','SavedMohawkStations',6,16),
        ('mohawk-belly','mohawk-stations','SavedMohawkStations',6,4),
        ('ship-clock','ship-timer','SavedBrigScreens',2,15),
        ('ship-timer','ship-timer','SavedBrigScreens',2,16),
        ('ship-suit-storage','ship-suit-storage','SavedBushSuitLockers',3,16),
        ('ship-gym','ship-gym','SavedBushGymMachines',2,11),
        ('ship-treadmill','ship-gym','SavedBushGymMachines',2,3),
        ('ship-shuttle-consoles','ship-shuttle-consoles','SavedShuttleConsoleBays',4,17),
    ):
        marker=GENERATED/f'architecture-{proof}-connected.json'
        if not marker.exists():
            continue
        cases=read(marker)['cases']
        assert len(cases)==count and all(k.startswith(prefix+'(') and v=='Passed' for k,v in cases.items())
        rows=read(GENERATED/f'architecture-{family}-review.json')['placements']
        assert len(rows)==2*sites
        assert [r|{'mode':'whole'} for r in rows if r['mode']=='region']==[r for r in rows if r['mode']=='whole']
        for row in rows:
            if row['mode']!='region':
                continue
            key=row['path'],row['uid']
            assert key in placements and key not in reviews
            if family=='mohawk-belly':
                assert row['rampEdgeSamples'][2] and row['rampEdgeSamples'][5]
            for gap in row['gaps'].values():
                assert min(gap.values(),default=0)>=-1e-6 if isinstance(gap,dict) else gap>=-1e-6
            if family in ('ship-clock','ship-timer'):
                assert row['gaps'][str(row['wall'])]==0
                if row['blockers']:
                    continue
            reviews[key]=family+(' with unexported neighbors' if row.get('missing') else '')
    fridges = read(GENERATED/'architecture-hunter-refrigerators-review.json')
    if fridges.get('connectedViewport', {}).get('result') == 'Passed':
        for row in fridges['placements']:
            if row['mode']!='region' or row['pose']!='fridge1':
                continue
            key = row['path'],row['uid']
            assert key in placements and key not in reviews
            assert not any(v['envelopeFindings'] for v in fridges['placements'] if (v['path'],v['uid'])==key)
            reviews[key] = ('Hunter refrigerator; neighboring fixture fit open'
                            if row['otherNeighbors'] else 'hunter-refrigerators')
    closets = read(GENERATED/'architecture-hunter-storage-closets-review.json')
    if closets.get('connectedViewport', {}).get('result') == 'Passed':
        for row in closets['placements']:
            for finding in row['envelopeFindings'].values():
                assert finding['overlappingCuboidPairs'] == 0 and finding['rearClearance'] > 0
            if row['mode'] != 'region' or row['pose'] != 'closed':
                continue
            key = row['path'], row['uid']
            assert key in placements and key not in reviews
            reviews[key] = ('Hunter storage closet; neighboring fixture fit open'
                            if row['otherNeighbors'] else 'hunter-storage-closets')
    power = read(GENERATED/'architecture-hunter-power-bays-review.json')
    if power.get('connectedViewport', {}).get('result') == 'Passed':
        for row in power['placements']:
            if row['mode'] != 'region' or not row['path'].endswith('/huntership.yml') or row['solidFindings']:
                continue
            key = row['path'], row['uid']
            assert key in placements and key not in reviews and placements[key][0] == row['prototype']
            assert row['terminalClearance'] is None or row['terminalClearance'] >= .005
            reviews[key] = ('Hunter main power bay; neighboring fixture fit open'
                            if row['otherNeighbors'] else 'hunter-main-power-bay')
    connected = read(GENERATED/'architecture-hunter-power-overwatch-connected.json')['cases']
    for test in ('SavedControlCasesMeetTheirMountsAndNeighbors', 'SavedBatteryDisplaysAndFloorConnections'):
        assert sum(name.startswith(test+'(') and outcome == 'Passed' for name,outcome in connected.items()) == 2
    for family in ('overwatch-upright','lower-overwatch-review','generator-vent-fit','transformer-fit'):
        batch = read(GENERATED/f'architecture-hunter-{family}.json')
        for row in batch['placements']:
            key = row.get('path',batch.get('path')),row['uid']
            assert not row.get('intersectingNeighborCuboids') and not row.get('solidIntersections')
            assert row.get('footSamples') or row.get('padSamples') or row.get('bearingSamples') or row.get('contacts')
            if row['mode'] != 'region':
                continue
            assert key in placements and key not in reviews
            reviews[key] = ('Hunter forward grille; adjacent machinery sightline open'
                            if 'VentForward' in row.get('model','') else 'hunter-'+family)
    telecom = read(GENERATED/'architecture-hunter-telecom-connected.json')
    if telecom['cases'].get('SavedReceiverBusAndServerLayers') == 'Passed':
        survey = read(GENERATED/'architecture-hunter-telecom-survey.json')['placements']
        fit = read(GENERATED/'architecture-hunter-telecom-fit.json')['placements']
        assert len(survey) == 3
        for site in survey:
            key = site['path'],site['uid']
            rows = [r for r in fit if r['uid'] == site['uid']]
            assert len(rows)==2 and {r['mode'] for r in rows} == {'region','whole'}
            assert all(r['bottom']==0 and not any(r['intersectingPairs'].values()) for r in rows)
            assert key not in reviews and placements[key][0] == site['prototype']
            reviews[key] = 'hunter-telecom'
    def connected_pair(name, prefix):
        evidence = GENERATED/f'architecture-hunter-{name}-connected.json'
        if not evidence.exists():
            return False
        cases = read(evidence)['cases']
        return all(sum(test.startswith(f'{prefix}("{save}",') and result=='Passed'
                       for test,result in cases.items()) == 1 for save in ('huntership','huntership_lower'))
    if connected_pair('bay-glass','SavedBatteryDisplaysAndFloorConnections'):
        glass = read(GENERATED/'architecture-hunter-bay-glass-fit.json')['placements']
        sites = read(GENERATED/'architecture-hunter-bay-glass.json')['placements']
        for mode in ('region','whole'):
            views = [r for r in glass if r['mode']==mode]
            assert len(views)==12 and not any(r['solidIntersections'] for r in views)
            assert sum(r['frontSamples']+r['sideSamples'] for r in views)==5964
            assert sum(r['batterySightlines'] for r in views)==6432
            for r in views:
                if not r['battery']:
                    continue
                site, = [s for s in sites if s['path']==r['path'] and s['mode']==mode and s['pane']==r['uid']]
                wire, = site['cables']
                assert site['uid']==r['battery'] and r['contacts'][str(wire)] > 0
                if mode=='region':
                    for uid in (wire,site['uid']):
                        key = r['path'],uid
                        assert key not in reviews and key in placements
                        reviews[key]='hunter-lower-power-bay'
        if connected_pair('oxygen-ports','SavedCoveredPortAndCanisters'):
            oxygen = read(GENERATED/'architecture-hunter-oxygen-fit.json')['placements']
            assert len(oxygen)==10
            for row in oxygen:
                assert row['painted']==454 and not row['solidIntersections']
                if row['ports']:
                    assert row['portPixels']==387 and row['footContact'] > 0
                if row['mode']=='region':
                    for uid in [row['uid'],*row['ports']]:
                        key = row['path'],uid
                        assert key not in reviews and key in placements
                        open_peers = [n for n in row['unexported'] if not n['prototype'].startswith('CMUHunterShipRedGlowFloorLight')]
                        reviews[key]='Hunter oxygen bay; adjacent equipment fit open' if open_peers else 'hunter-oxygen-bay'
            cold = read(GENERATED/'architecture-hunter-cooling-fit.json')['placements']
            assert len(cold)==6 and all(row['faceSamples'] in (644,646) for row in cold)
            for row in cold:
                if row['mode']=='region':
                    key = row['path'],row['uid']
                    assert key in placements and key not in reviews
                    reviews[key] = 'Hunter cooling equipment; local mesh verified, adjacent equipment fit open'
    for name,prefix,expected in (('side-monitors','SavedMonitorsFaceTheAisle',2),
                                 ('side-terminals','SavedTerminalPadsMeetTheWall',3)):
        proof = GENERATED/f'architecture-hunter-{name}-connected.json'
        if not proof.exists():
            continue
        cases = read(proof)['cases']
        assert sum(key.startswith(prefix+'(') and value=='Passed' for key,value in cases.items())==expected
        evidence = read(GENERATED/f'architecture-hunter-{name}-review.json')
        for row in evidence['placements']:
            if name=='side-monitors':
                assert row['paintedAndBacked']==171 and set(row['unexported'])<={104029,104030}
            else:
                assert row['padSamples']==48 and row['displaySamples']==145 and row['exposedTraySamples']==124
                assert set(row['unexported'])<={303323,303324}
            if row['mode']=='region':
                key=row['path'],row['uid']
                assert key in placements and key not in reviews
                reviews[key]='hunter-'+name
        if name=='side-terminals':
            assert len(evidence['items'])==4
            for item in evidence['items']:
                if item['mode']=='region':
                    key=item['path'],item['uid']
                    assert key in placements and key not in reviews
                    reviews[key]='hunter-terminal-table-items'
    cabinets = GENERATED/'architecture-colmartech-connected.json'
    if cabinets.exists():
        cases=read(cabinets)['cases']
        for family,count,test in [('clothing',85,'ClothingLayersFollowTheStockCabinet'),
                                  ('gear',70,'GearLayersFollowTheStockCabinet'),
                                  ('service',35,'ServiceCabinetsFollowStockTiming')]:
            if cases.get(test)!='Passed':
                continue
            data=read(GENERATED/f'architecture-colmartech-{family}-review.json')
            assert len(data['placements'])==2*count and not any(r['overlaps'] for r in data['placements'])
            for row in data['placements']:
                if row['mode']=='region':
                    key=row['path'],row['uid']
                    assert key in placements and key not in reviews
                    reviews[key]='colmartech-'+family+(' with unexported neighbors' if row['missing'] else '')
    stock = GENERATED/'architecture-stock-terminals-connected.json'
    if stock.exists():
        cases=read(stock)['cases']
        assert sum(k.startswith('SavedStockTerminalsMeetTheirSupports(') and v=='Passed' for k,v in cases.items())==3
        rows=read(GENERATED/'architecture-stock-terminals-review.json')['placements']
        assert len(rows)==30 and all(r['contacts'] and not r['overlaps'] for r in rows)
        for row in rows:
            if row['mode']=='region':
                key=row['path'],row['uid']
                assert key in placements and key not in reviews
                reviews[key]='ship-stock-terminal'+(' with unexported neighbors' if row['missing'] else '')
    for family,proof,prefix,count,sites in (
        ('lexington','lexington','SavedLexingtonTandemScreens',1,2),
        ('records','stock-terminals','SavedStockTerminalsMeetTheirSupports',3,7),
        ('watch','watch-stations','SavedWatchAndMappingStations',2,10),
        ('techweb','watch-stations','SavedWatchAndMappingStations',2,6),
    ):
        marker=GENERATED/f'architecture-{proof}-connected.json'
        if not marker.exists():
            continue
        cases=read(marker)['cases']
        assert sum((k==prefix or k.startswith(prefix+'(')) and v=='Passed' for k,v in cases.items())==count
        rows=read(GENERATED/f'architecture-ship-{family}-review.json')['placements']
        regional=[r for r in rows if r['mode']=='region']
        assert len(regional)==sites and [r|{'mode':'whole'} for r in regional]==[r for r in rows if r['mode']=='whole']
        for row in regional:
            key=row['path'],row['uid']
            assert key in placements and key not in reviews
            reviews[key]='ship-'+family+(' with unexported neighbors' if row['missing'] else '')
    desks = GENERATED/'architecture-bush-computers-connected.json'
    if desks.exists():
        cases=read(desks)['cases']
        assert sum(k.startswith('SavedBushRowsRemainOnTheDesk(') and v=='Passed' for k,v in cases.items())==3
        rows=read(GENERATED/'architecture-bush-computers-review.json')['placements']
        assert len(rows)==24 and all(r['deskContacts'] for r in rows)
        for row in rows:
            if row['mode']=='region':
                key=row['path'],row['uid']
                assert key in placements and key not in reviews
                reviews[key]='bush-desk-row'+(' with unexported neighbors' if row['missing'] else '')
    worktops = GENERATED/'architecture-hunter-worktops-connected.json'
    if worktops.exists():
        assert read(worktops)['cases']=={'SavedWorktopsAndShelves':'Passed'}
        items=read(GENERATED/'architecture-hunter-worktops-review.json')['placements']
        assert len(items)==20 and all(r['contacts'] for r in items)
        for row in items:
            if row['mode']=='region' and row['uid'] in (202320,202321,202322,202323,203783,203784):
                key=row['path'],row['uid']
                assert key in placements and key not in reviews
                reviews[key]='Hunter worktop or rack, narrow contact or cable review' if row['uid'] in (202320,203783,203784) else 'hunter-worktops'
    exhibits = GENERATED/'architecture-hunter-exhibits-connected.json'
    if exhibits.exists():
        cases = read(exhibits)['cases']
        assert sum(k.startswith('SavedExhibitsHaveTheStockFramesAndSupport(') and v=='Passed' for k,v in cases.items())==3
        evidence = read(GENERATED/'architecture-hunter-exhibits-review.json')
        assert len(evidence['frames'])==32 and len(evidence['placements'])==32
        for row in evidence['placements']:
            assert not row['solidIntersections'] and all(not v['painted'] for v in row['transparentCutouts'].values())
            if row['mode']=='region':
                key=row['path'],row['uid']
                assert key in placements and key not in reviews
                peers=[n for n in row['unexported'] if not n['prototype'].startswith('CMUHunterShipRedGlowFloorLight')]
                reviews[key]='Hunter exhibit with nearby props pending review' if peers else 'hunter-exhibits'
    rays = read(GENERATED/'architecture-hunter-generator-sightlines.json')
    guard_fit = read(GENERATED/'architecture-hunter-bay-glass-fit.json')
    oxygen_fit = read(GENERATED/'architecture-hunter-oxygen-fit.json')
    if rays['exports']==guard_fit['exports']==oxygen_fit['exports']:
        assert len(rays['placements'])==20
        for sight in rays['placements']:
            assert len(sight['sightlines'])==2 and all(s['grilleBlocked']==0 for s in sight['sightlines'])
            if sight['mode']=='region':
                key = sight['path'],sight['grille']
                assert reviews[key]=='Hunter forward grille; adjacent machinery sightline open'
                reviews[key]='hunter-generator-vent-fit'
    arrows = read(GENERATED/'architecture-hunter-power-arrows-review.json')
    for probe in arrows['stripeArrowOrder']['probes']:
        assert probe['sharedPaint'] == 15 and not probe['terminalAboveArrow'] and not probe['differingColors']
        if probe['mode'] == 'region':
            row, = [r for r in arrows['placements'] if r['uid'] == probe['terminal'] and r['mode'] == 'region']
            key = row['path'],row['uid']
            assert key in placements and key not in reviews and not row['solidFindings']
            reviews[key] = 'hunter-main-power-bay'
    if banks.get('connectedViewport', {}).get('result') == 'Passed':
        for row in banks['placements']:
            if row['mode'] != 'region':
                continue
            batch = 'Hunter loadout bank; neighboring fixture fit open' if row['unmodeledNeighbors'] else 'hunter-loadout-banks'
            for uid in row['sections']:
                key = row['path'], uid
                assert key in placements and key not in reviews
                reviews[key] = batch
    for row in read(GENERATED/'architecture-hunter-master-hull-findings.json')['placements']:
        key=row['path'],row['uid']
        assert key in placements and key in reviews, key
        reviews[key]=row['family']+('; master furnished fit open' if row.get('furnishedSceneContacts') else '; master hull fit open')
    for row in read(GENERATED/'architecture-hunter-plinth-fit-review.json')['placements']:
        if row['mode']=='region' and row['stage']=='saved' and row['hullIntersections']==0:
            key=row['path'],row['uid']
            assert reviews[key]=='ancient coffin; master hull fit open'
            reviews[key]='hunter-plinth-fit'
    throne=read(GENERATED/'architecture-hunter-bone-throne-review.json')['placements']
    for uid in throne['owners'].values():
        reviews[throne['path'],uid]='hunter-bone-throne'
    for row in read(GENERATED/'architecture-mohawk-camera-brackets-review.json')['placements']:
        reviews[row['map'],row['uid']]='mohawk-camera-brackets'
    for row in read(GENERATED/'architecture-orbital-workstation-review.json')['placements']:
        reviews[row['map'],row['chair']]='orbital-workstation chair'
        assert row['supportedFootPairs'] and row['projectedSourcePixels']>0
        reviews[row['map'],row['console']]='Orbital assembly fit study, shared console and power review pending with fixture owner'
    rack_hold=read(GENERATED/'architecture-hunter-shelf-equipment-selection.json')['held']
    catalog={r['id']:r for r in read(GENERATED/'all-maps/inventory.json')['prototypes']}
    ship_refs={ref for (path,_),(ref,_,_) in placements.items() if SHIP_DIRS.intersection(Path(path).parts)}
    result=defaultdict(list)
    for key,(ref,reason,detail) in sorted(placements.items()):
        path,uid=key
        r=catalog[ref]
        if key in reviews:
            batch=reviews[key]
        elif key in displays:
            batch='Hunter gallery mounting review'
        elif key in rack_items and ref in rack_hold:
            batch=rack_hold[ref]['reason']
        elif ref not in ship_refs:
            batch='No ship placement of this prototype in stage 55'
        elif 'CMUMohawkRampControl' in r['ancestors'] and (r.get('sprite') or {}).get('offset') in ('0,0.5','0, 0.5'):
            batch='Lower ramp control case draft; no permanent backing'
        elif 'BaseItem' in r['ancestors'] and 'Item' in r['components']:
            batch='Loose equipment; review fixture appearance if displayed'
        elif 'MobState' in r['components']:
            batch='Mob presentation'
        else:
            batch='Ship-associated structure or fixture requiring family review'
        result[batch].append([path,uid,ref])
    counts={k:len(v) for k,v in result.items()}
    families=defaultdict(Counter)
    for path,uid,ref in result['Ship-associated structure or fixture requiring family review']:
        sprite=catalog[ref].get('sprite') or {}
        families[sprite.get('sprite') or '(no base RSI)'][ref]+=1
    open_families=[dict(sprite=key,placements=sum(counts.values()),byPrototype=dict(counts.most_common()))
                   for key,counts in families.items()]
    open_families.sort(key=lambda r:(-r['placements'],r['sprite']))
    report=dict(openFamilies=open_families,stage=55,sourceManifest=stage['candidateManifestSha256'],distinctSaves=len(paths),
                totalPlacements=len(placements),counts=counts,placements=dict(result),
                note='Ship affiliation includes placements elsewhere of prototypes saved on ship, dropship, shuttle or vehicle maps. A family-review entry is open. Ship affiliation alone does not establish a mount.')
    latest = read(GENERATED/'stage60-remaining-models.json')
    preview = read(GENERATED/'stage60-seeded-map-coverage.json')
    expectation_file = audit.parent/'cmu-master-stage60-preview-census/expectations.json'
    assert sha256(expectation_file.read_bytes()).hexdigest() == preview['expectationsSha256']
    assert preview['candidateManifestSha256'] == latest['candidateManifestSha256']
    seeded60 = {(p,u):ref for p,u,ref,_,_ in read(expectation_file)}
    pending60 = {}
    variants60 = sorted((audit/'stage60-strict-queue').glob('*.json'))
    assert len(variants60) == latest['configuredMaps']
    for file in variants60:
        variant = read(file)
        for level,uid,ref,*_ in variant['rejected']:
            key = variant['levels'][str(level)],uid
            if key in seeded60:
                assert ref == seeded60[key]
            else:
                assert pending60.setdefault(key,ref) == ref
    assert len(pending60) == latest['remainingSavedPlacements']
    open_rows = result['Ship-associated structure or fixture requiring family review']
    represented = [[p,u,ref] for p,u,ref in open_rows if pending60.get((p,u)) != ref]
    report['stage60Comparison'] = dict(candidateManifest=latest['candidateManifestSha256'],
        distinctRemaining=len(pending60),openFamilyRowsStillRemaining=len(open_rows)-len(represented),
        openFamilyRowsOutsideRemaining=represented)
    integrated = read(GENERATED/'stage61-strict-placement-review.json')
    catalog_check = read(GENERATED/'stage61-candidate-validation.json')
    assert integrated['candidateManifestSha256']==catalog_check['manifestSha256']
    added = Counter()
    site_groups = {(p,u):group for group,sites in result.items() for p,u,ref in sites}
    for path,save in integrated['savedMaps'].items():
        assert not save['lost']
        for uid,ref in save['gained'].items():
            key = path,int(uid)
            assert placements[key][0]==ref
            added[site_groups[key]]+=1
    assert sum(added.values())==integrated['gainedDistinctSavedPlacements']
    report['stage61SelectionDelta'] = dict(candidateManifest=catalog_check['manifestSha256'],source='stage61-strict-placement-review.json',
                                          gainedByDisposition=dict(added),lost=integrated['lostDistinctSavedPlacements'])
    stage62 = read(GENERATED/'stage62-integration-review-queue.json')
    contacts = read(GENERATED/'stage62-medical-case-headgear-contact-review.json')
    assert stage62['candidateManifestSha256'] == contacts['candidateManifestSha256']
    open_rows = result['Ship-associated structure or fixture requiring family review']
    open_keys = {(path,uid):ref for path,uid,ref in open_rows}
    candidate_sources = {}
    for filename,items in stage62['byDefinitionFile'].items():
        refs = {ref for item in items for ref in item['sourcePrototypes']}
        sites = [row for row in open_rows if row[2] in refs]
        if sites:
            candidate_sources[filename] = sites
    findings = []
    for finding in contacts['overlapsAtMatchedTransforms']:
        key = finding['map'],finding['targetUid']
        if key in open_keys:
            assert open_keys[key] == finding['target']
            findings.append(finding)
    report['stage62PendingIntegration'] = dict(candidateManifest=stage62['candidateManifestSha256'],
        pendingDefinitionsWithOpenSites=candidate_sources,masterContactFindings=findings,
        scope='Intersection with the pending integration definition list. A prototype reference does not establish saved-site selection or clearance.')
    strict = read(GENERATED/'stage62-strict-placement-review.json')
    seeded = read(GENERATED/'stage62-seeded-map-coverage.json')
    assert strict['candidateManifestSha256'] == seeded['candidateManifestSha256'] == stage62['candidateManifestSha256']
    new_seeded = {(r['map'],r['uid']):r['prototype'] for r in seeded['newPlacements']}
    gained, lost = Counter(), {}
    selected_open = []
    for path, save in strict['savedMaps'].items():
        for uid, ref in save['gained'].items():
            key = path, int(uid)
            assert placements[key][0] == ref
            gained[site_groups[key]] += 1
            if key in open_keys:
                selected_open.append([*key, ref])
        for uid, ref in save['lost'].items():
            lost[path,int(uid)] = ref
    assert sum(gained.values()) == strict['gainedDistinctSavedPlacements']
    assert len(lost) == strict['lostDistinctSavedPlacements'] and lost == new_seeded
    report['stage62SelectionDelta'] = dict(source='stage62-strict-placement-review.json',
        candidateManifest=strict['candidateManifestSha256'],gainedByDisposition=dict(gained),
        openSitesSelected=selected_open,strictLossesRecoveredBySeededPreview=len(lost),
        selectedOpenSitesWithContactFindings=[[f['map'],f['targetUid'],f['neighborUid']] for f in findings
            if [f['map'],f['targetUid'],f['target']] in selected_open])
    if master:
        # Keep the original stage-55 classification visible. Calculate the work still needed
        # from actual saved-map selection, independent of model aliases or source ownership.
        selected={}
        stages={}
        last=65
        while all((master/f'stage{last+1}-{suffix}.json').exists()
                  for suffix in ('strict-placement-review','candidate-validation')):
            last+=1
        for number in range(61,last+1):
            delta=read(master/f'stage{number}-strict-placement-review.json')
            validation=read(master/f'stage{number}-candidate-validation.json')
            assert validation['manifestSha256']==delta['candidateManifestSha256']
            assert set(delta['savedMaps'])==set(master_maps)
            stages[number]=validation['manifestSha256']
            for path,save in delta['savedMaps'].items():
                assert save['sourceSha256']==master_maps[path]['sourceSha256']
                for uid,ref in save['lost'].items():
                    selected.pop((path,int(uid)),None)
                for uid,ref in save['gained'].items():
                    key=path,int(uid)
                    if key in open_keys:
                        assert placements[key][0]==ref and key not in selected
                        selected[key]=number
        report['masterSelection']=dict(manifests=stages,
            alreadyRepresented=[[p,u,placements[p,u][0],n] for (p,u),n in sorted(selected.items())],
            pendingFamilyReview=[[p,u,r] for p,u,r in open_rows if (p,u) not in selected],
            contactReview=report['stage62SelectionDelta']['selectedOpenSitesWithContactFindings'],
            scope='Strict saved-site selection only. Retain outstanding master contact reviews.')
    (GENERATED/'architecture-ship-assembly-queue.json').write_text(json.dumps(report,separators=(',',':'))+'\n',encoding='utf-8')
    print(counts)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('audit',type=Path)
    parser.add_argument('--master',type=Path,help='Master generated reviews through at least stage 65')
    args=parser.parse_args()
    main(args.audit,args.master)
