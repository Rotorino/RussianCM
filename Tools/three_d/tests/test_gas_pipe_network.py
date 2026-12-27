import math
import unittest

from gas_pipe_network import GasPipeNetwork, rank_crossings
from scene import WorldTransforms


class GasPipeNetworkTest(unittest.TestCase):
    def test_crossing_tie_uses_map_allocation_order_after_prototype_migration(self):
        # The old and current IDs load into the same prototype group. The
        # record from the later old-ID section therefore allocates before B.
        def record(proto):
            return {'prototype':proto,'components':{'Transform':{'parent':1}}}

        records={100:record('A'),2:record('B'),90:record('A')}
        records[90]['savedPrototype']='OldA'
        instances=[{'id':uid,'prototype':records[uid]['prototype'],'modelId':'pipe',
                    'position':[0,0,0],'yaw':0,'gasPipeSleeves':[]} for uid in (2,90)]
        library={'pipe':{'parts':[{'min':[0,0,0],'max':[1,1,.15]}]}}
        rank_crossings(instances,records,{},WorldTransforms(records),library)
        self.assertEqual(instances[0]['gasPipeRank'],1)
        self.assertNotIn('gasPipeRank',instances[1])

    def test_only_reciprocal_ports_on_the_same_grid_group_and_lane_connect(self):
        def pipe(x,y,ports,lane,**node_fields):
            return {'prototype':'Pipe','components':{
                'NodeContainer':{'nodes':{'pipe':{'__type_tag__':'PipeNode','nodeGroupID':'Pipe',
                                                 'pipeDirection':ports,**node_fields}}},
                'AtmosPipeLayers':{'pipeLayer':lane},
                'Transform':{'anchored':True,'parent':1,'pos':[x+.5,y+.5]}}}

        records={1:{'prototype':'','components':{'MapGrid':{}}},
                 2:pipe(0,0,'TNorth',1),3:pipe(0,1,'South',1),4:pipe(1,0,'North',1),
                 5:pipe(-1,0,'East',0),6:pipe(-1,0,'East',1,connectionsEnabled=False),
                 7:pipe(1,0,'West',1,nodeGroupID='Other'),8:pipe(-1,0,'East',1)}
        records[4]['components']['Transform']['rot']=f'{math.pi/2} rad'
        records[8]['components']['Transform']['anchored']=False
        transforms=WorldTransforms(records)
        network=GasPipeNetwork(records,{'Pipe':{}},transforms)
        self.assertEqual(network.connections(2),(0,9,0))
        self.assertEqual(network.connections(3),(0,2,0))
        self.assertEqual(network.connections(4),(0,4,0))
        records[6]['components']['NodeContainer']['nodes']['pipe']['connectionsEnabled']=True
        self.assertEqual(GasPipeNetwork(records,{'Pipe':{}},transforms).connections(2),(0,13,0))

    def test_locked_manifold_keeps_each_node_layer(self):
        default={'NodeContainer':{'nodes':{
            str(i):{'__type_tag__':'PipeNode','pipeLayer':i,'pipeDirection':'Fourway','nodeGroupID':'Pipe'}
            for i in range(3)}},'AtmosPipeLayers':{'pipeLayersLocked':True,'pipeLayer':0}}
        records={1:{'prototype':'','components':{'MapGrid':{}}}}
        for uid,(x,y) in enumerate(((0,0),(1,0),(0,1)),2):
            records[uid]={'prototype':'Manifold','components':{'Transform':{
                'anchored':True,'parent':1,'pos':[x+.5,y+.5]}}}
        network=GasPipeNetwork(records,{'Manifold':default},WorldTransforms(records))
        self.assertEqual(network.connections(2),(9,9,9))
