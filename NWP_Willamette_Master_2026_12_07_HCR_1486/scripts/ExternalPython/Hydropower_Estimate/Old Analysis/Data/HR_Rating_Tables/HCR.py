# -*- coding: utf-8 -*-
"""
Created on Fri Jun  2 10:19:21 2023

Min_Gate_Opening_Check


@author: g2encjer
"""

import pandas as pd

one_spwy_gate = {
    'Elev': [1497,1498,1499,1500,1501,1502,1503,1504,1505,1506,1507,1508,1509,1510,1511,1512,1513,1514,1515,1516,1517,1518,1519,1520,1521,1522,1523,1524,1525,1526,1527,1528,1529,1530,1531,1532,1533,1534,1535,1536,1537,1538,1539,1540,1541,1542,1543
],
    '1G_Min': [80,90,110,120,250,280,290,310,330,520,540,560,580,600,620,860,880,910,930,950,1220,1250,1270,1300,1330,1350,1650,1680,1710,1740,1770,2090,2130,2160,2190,2220,2250,2600,2640,2670,2700,2740,3120,3150,3190,3220,3260
],
    '1G_Max': [250,490,750,1040,1370,1720,2110,2520,2960,3420,3620,4120,4630,5170,5730,6320,6920,7540,8180,8840,9520,10220,10930,11660,12410,13180,13960,14760,15580,16410,16760,18130,18490,19940,20310,20680,22200,22580,24160,24550,26170,26570,28050,28470,29980,30410,31950
],
    'Free Flow': [250,550,910,1320,1790,2300,2850,3430,4060,4720,5410,6130,6870,7650,8460,9290,10150,11030,11930,12860,13820,14790,15790,16810,17850,18910,19990,21090,22210,23350,24500,25680,26870,28090,29320,30560,31830,33110,34410,35720,37050,38400,39760,41140,42540,43950,45370
]
}

SPWY_Rating = pd.DataFrame(one_spwy_gate)

SPWY_Rating['2G_Min'] = SPWY_Rating['1G_Min'] * 2
SPWY_Rating['3G_Min'] = SPWY_Rating['1G_Min'] * 3


SPWY_Rating['2G_Max'] = SPWY_Rating['1G_Max'] * 2
SPWY_Rating['3G_Max'] = SPWY_Rating['1G_Max'] * 3


# Define the column headers for the new table
Min_Flow = [400, 1000, 1400]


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
        else:
            row.append(0)  # If no condition is satisfied, add 0 as the default value
    rows.append(row)

SPWY_Gates_Used = pd.DataFrame(rows, columns = Min_Flow)
SPWY_Gates_Used['Elev'] = SPWY_Rating['Elev']



one_RO_gate = {
    'Elev': [1430,1440,1450,1460,1470,1480,1490,1500,1510,1520,1530,1540,1543
],
    '1G_Min': [224.5,275,315.5,299.5,378.5,414.5,442,468,494,520,546,567,573.5
],
    '1G_Max': [1350,1902.5,2285,2595,2847.5,3100,3317.5,3537.5,3725,3915,4100,4287.5,4340
],
    'Free Flow': [1550,2380,2885,3245,3560,3875,4145,4415,4657.5,4900,5115,5330,5380
]
}

RO_Rating = pd.DataFrame(one_RO_gate)

RO_Rating['2G_Min'] = RO_Rating['1G_Min'] * 2

RO_Rating['2G_Max'] = RO_Rating['1G_Max'] * 2




# Define the column headers for the new table
Min_Flow = [400, 1000, 1400]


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
        else:
            row.append(0)  # If no condition is satisfied, add 0 as the default value
    rows.append(row)

RO_Gates_Used = pd.DataFrame(rows, columns = Min_Flow)
RO_Gates_Used['Elev'] = RO_Rating['Elev']



