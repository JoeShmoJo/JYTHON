# -*- coding: utf-8 -*-
"""
Created on Fri Jun  2 10:19:21 2023

Min_Gate_Opening_Check


@author: g2encjer
"""

import pandas as pd

one_spwy_gate = {
    'Elev': [598,599,600,601,602,603,604,605,606,607,608,609,610,611,612,613,614,615,616,617,618,619,620,621,622,623,624,625,626,627,628,629,630,631,632,633,634,635,636,637,638,639,640,641
],
    '1G_Min': [90,100,110,250,270,290,300,320,340,520,550,570,590,610,830,860,880,910,930,950,970,990,1020,1040,1060,1080,1100,1110,1130,1150,1170,1190,1210,1220,1240,1260,1270,1290,1310,1320,1340,1350,1370,1380
],
    '1G_Max': [200,490,850,1280,1640,2010,2420,2850,3300,3780,4290,4820,5370,5950,6550,6810,7440,8090,8760,9460,10170,10900,11650,12430,13220,14030,14850,15700,16560,16920,18350,18720,20200,20590,22120,22520,24130,24540,26240,26670,27090,28860,29300,31130
],
    'Free Flow': [200,490,850,1280,1770,2300,2870,3490,4150,4840,5570,6340,7130,7950,8810,9690,10600,11540,12500,13490,14510,15540,16610,17690,18800,19930,21080,22250,23440,24660,25890,27150,28420,29710,31030,32360,33710,35070,36460,37860,39290,40720,42180,43650
]
}

SPWY_Rating = pd.DataFrame(one_spwy_gate)

SPWY_Rating['2G_Min'] = SPWY_Rating['1G_Min'] * 2
SPWY_Rating['3G_Min'] = SPWY_Rating['1G_Min'] * 3
SPWY_Rating['4G_Min'] = SPWY_Rating['1G_Min'] * 4

SPWY_Rating['2G_Max'] = SPWY_Rating['1G_Max'] * 2
SPWY_Rating['3G_Max'] = SPWY_Rating['1G_Max'] * 3
SPWY_Rating['4G_Max'] = SPWY_Rating['1G_Max'] * 4



# Define the column headers for the new table
Min_Flow = [1000, 1200, 1500]


# Create an empty list to store the rows of the new table
rows = []

# Iterate over each elevation in the 'Elev' column
for index in SPWY_Rating.index:
    # Create an empty list to store the cells of the current row
    row = []
    
    # Iterate over each column header
    for min_flow in Min_Flow:
        # Check the conditions and assign the value accordingly
        if SPWY_Rating.loc[SPWY_Rating.index == index, '1G_Min'].values[0] < min_flow < SPWY_Rating.loc[SPWY_Rating.index == index, '1G_Max'].values[0]:
            row.append(1)
        elif SPWY_Rating.loc[SPWY_Rating.index == index, '2G_Min'].values[0] < min_flow < SPWY_Rating.loc[SPWY_Rating.index == index, '2G_Max'].values[0]:
            row.append(2)
        elif SPWY_Rating.loc[SPWY_Rating.index == index, '3G_Min'].values[0] < min_flow < SPWY_Rating.loc[SPWY_Rating.index == index, '3G_Max'].values[0]:
            row.append(3)
        elif SPWY_Rating.loc[SPWY_Rating.index == index, '4G_Min'].values[0] < min_flow < SPWY_Rating.loc[SPWY_Rating.index == index, '4G_Max'].values[0]:
            row.append(4)
        else:
            row.append(0)  # If no condition is satisfied, add 0 as the default value
    rows.append(row)

SPWY_Gates_Used = pd.DataFrame(rows, columns = Min_Flow)
SPWY_Gates_Used['Elev'] = SPWY_Rating['Elev']




