# -*- coding: utf-8 -*-
"""
Created on Fri Jun  2 10:19:21 2023

Min_Gate_Opening_Check


@author: g2encjer
"""

import pandas as pd


one_spwy_gate = {
    'Elev': [970, 971, 972, 973, 974, 975, 976, 977, 978, 979, 980, 981, 982, 983, 984, 985, 986, 987, 988, 989, 990, 991, 992, 993, 994, 995, 996, 997, 998, 999, 1000, 1001, 1002, 1003, 1004, 1005, 1006, 1007, 1008, 1009, 1010, 1011, 1012, 1013, 1014, 1015],
    '1G_Min': [20, 30, 30, 30, 170, 180, 200, 210, 220, 410, 420, 440, 460, 470, 490, 510, 520, 530, 550, 560, 570, 590, 600, 610, 630, 640, 650, 660, 670, 680, 690, 700, 710, 730, 740, 750, 760, 770, 780, 780, 790, 800, 810, 820, 830, 840],
    '1G_Max': [220, 520, 800, 1110, 1450, 1820, 2220, 2650, 2980, 3460, 3960, 4490, 5040, 5610, 6210, 6830, 7470, 8130, 8820, 9520, 10250, 10990, 11750, 12540, 13340, 14150, 14990, 15340, 16210, 17090, 17450, 18900, 19270, 20780, 21170, 22760, 23160, 24820, 25240, 26950, 27380, 29140, 29590, 31220, 31670, 32120],
    'Free Flow': [220, 520, 890, 1320, 1810, 2350, 2930, 3550, 4210, 4910, 5640, 6410, 7200, 8030, 8890, 9770, 10690, 11630, 12590, 13580, 14600, 15640, 16700, 17790, 18900, 20030, 21180, 22360, 23550, 24770, 26000, 27260, 28540, 29830, 31150, 32480, 33830, 35200, 36590, 37990, 39410, 40850, 42310, 43790, 45280, 46780]
}


SPWY_Rating = pd.DataFrame(one_spwy_gate)

SPWY_Rating['2G_Min'] = SPWY_Rating['1G_Min'] * 2
SPWY_Rating['2G_Max'] = SPWY_Rating['1G_Max'] * 2



# Define the column headers for the new table
Min_Flow = [50,600,800, 1100, 1500]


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
        else:
            row.append(0)  # If no condition is satisfied, add 0 as the default value
    rows.append(row)

SPWY_Gates_Used = pd.DataFrame(rows, columns = Min_Flow)
SPWY_Gates_Used['Elev'] = SPWY_Rating['Elev']



one_RO_gate = {
    'Elev': [910, 920, 930, 940, 950, 960, 970, 980, 990, 1000, 1010, 1015],
    '1G_Min': [455, 468, 482, 495, 507, 520, 532, 543, 555, 566, 577, 583],
    '1G_Max': [3250, 3350, 3451, 3547, 3638, 3728, 3816, 3901, 3983, 4066, 4151, 4190],
    'Free Flow': [5124, 5282, 5445, 5587, 5733, 5875, 6013, 6148, 6282, 6412, 6538, 6603]
}

RO_Rating = pd.DataFrame(one_RO_gate)

RO_Rating['2G_Min'] = RO_Rating['1G_Min'] * 2
RO_Rating['2G_Max'] = RO_Rating['1G_Max'] * 2



# Define the column headers for the new table
Min_Flow = [50,600,800, 1100, 1500]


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
