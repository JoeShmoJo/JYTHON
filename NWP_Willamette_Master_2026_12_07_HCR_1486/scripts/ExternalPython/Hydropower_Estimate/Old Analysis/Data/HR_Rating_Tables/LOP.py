# -*- coding: utf-8 -*-
"""
Created on Fri Jun  2 10:19:21 2023

Min_Gate_Opening_Check


@author: g2encjer
"""

import pandas as pd

one_spwy_gate = {
    'Elev': [889,890,891,892,893,894,895,896,897,898,899,900,901,902,903,904,905,906,907,908,909,910,911,912,913,914,915,916,917,918,919,920,921,922,923,924,925,926,927,928,929
],
    '1G_Min': [70,90,110,120,250,280,290,310,330,520,540,560,580,610,630,640,660,680,700,720,730,750,770,780,800,810,830,840,860,870,890,900,920,930,940,960,970,980,990,1010,1020
],
    '1G_Max': [260,490,740,1040,1370,1730,2120,2530,2850,3170,3650,4150,4670,5220,5790,6380,6990,7620,8280,8950,9640,10350,11070,11820,12580,13360,14160,14970,15810,16680,17030,18460,18830,19190,20690,21070,22630,23020,24450,24850,26310
],
    'Free Flow': [260,550,920,1340,1810,2320,2880,3480,4110,4770,5470,6200,6960,7740,8560,9400,10270,11160,12080,13020,13980,14970,15980,17010,18060,19130,20230,21340,22470,23620,24800,25990,27190,28420,29670,30930,32210,33500,34820,36150,37500
]
}

SPWY_Rating = pd.DataFrame(one_spwy_gate)

SPWY_Rating['2G_Min'] = SPWY_Rating['1G_Min'] * 2
SPWY_Rating['3G_Min'] = SPWY_Rating['1G_Min'] * 3
SPWY_Rating['4G_Min'] = SPWY_Rating['1G_Min'] * 4
SPWY_Rating['5G_Min'] = SPWY_Rating['1G_Min'] * 5


SPWY_Rating['2G_Max'] = SPWY_Rating['1G_Max'] * 2
SPWY_Rating['3G_Max'] = SPWY_Rating['1G_Max'] * 3
SPWY_Rating['4G_Max'] = SPWY_Rating['1G_Max'] * 4
SPWY_Rating['5G_Max'] = SPWY_Rating['1G_Max'] * 5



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
        elif SPWY_Rating.loc[SPWY_Rating.index == index, '5G_Min'].values[0] < min_flow < SPWY_Rating.loc[SPWY_Rating.index == index, '5G_Max'].values[0]:
            row.append(5)
        else:
            row.append(0)  # If no condition is satisfied, add 0 as the default value
    rows.append(row)

SPWY_Gates_Used = pd.DataFrame(rows, columns = Min_Flow)
SPWY_Gates_Used['Elev'] = SPWY_Rating['Elev']



one_RO_gate = {
    'Elev': [740,750,760,770,780,790,800,810,820,830,840,850,860,870,880,890,900,910,920,930,934
],
    '1G_Min': [178,236,282,322,358,390,420,448,474,499,522,545,567,587,608,627,646,684,682,700,707
],
    '1G_Max': [856,1341,1700,1982,2234,2461,2669,2885,3042,3212,3374,3528,3676,3819,3955,4087,4215,4340,4465,4579,4625
],
    'Free Flow': [702,1548,2070,2466,2842,3158,3446,3711,3958,4191,4411,4670,4822,5015,5200,5380,5553,5721,6005,6044,6106
]
}

RO_Rating = pd.DataFrame(one_RO_gate)

RO_Rating['2G_Min'] = RO_Rating['1G_Min'] * 2
RO_Rating['3G_Min'] = RO_Rating['1G_Min'] * 3
RO_Rating['4G_Min'] = RO_Rating['1G_Min'] * 4
RO_Rating['2G_Max'] = RO_Rating['1G_Max'] * 2
RO_Rating['3G_Max'] = RO_Rating['1G_Max'] * 3
RO_Rating['4G_Max'] = RO_Rating['1G_Max'] * 4



# Define the column headers for the new table
Min_Flow = [1000, 1200, 1500]


# Create an empty list to store the rows of the new table
rows = []

# Iterate over each elevation in the 'Elev' column
for index in RO_Rating.index:
    # Create an empty list to store the cells of the current row
    row = []
    
    # Iterate over each column header
    for min_flow in Min_Flow:
        # Check the conditions and assign the value accordingly
        if RO_Rating.loc[RO_Rating.index == index, '1G_Min'].values[0] < min_flow < RO_Rating.loc[RO_Rating.index == index, '1G_Max'].values[0]:
            row.append(1)
        elif RO_Rating.loc[RO_Rating.index == index, '2G_Min'].values[0] < min_flow < RO_Rating.loc[RO_Rating.index == index, '2G_Max'].values[0]:
            row.append(2)
        elif RO_Rating.loc[RO_Rating.index == index, '3G_Min'].values[0] < min_flow < RO_Rating.loc[RO_Rating.index == index, '3G_Max'].values[0]:
            row.append(3)
        elif RO_Rating.loc[RO_Rating.index == index, '4G_Min'].values[0] < min_flow < RO_Rating.loc[RO_Rating.index == index, '4G_Max'].values[0]:
            row.append(4)
        else:
            row.append(0)  # If no condition is satisfied, add 0 as the default value
    rows.append(row)

RO_Gates_Used = pd.DataFrame(rows, columns = Min_Flow)
RO_Gates_Used['Elev'] = RO_Rating['Elev']



