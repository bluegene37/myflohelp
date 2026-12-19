# Database Map quick guide

Database Map helps you see how MyFlo tables and programs connect.
You can look up any table and see what uses it.
You can also open any program and see every table it reads or writes.

## Opening Database Map

1. Sign in to the myFLO Help Center with an Admin or Developer account.
2. Open Studio from the top menu.
3. Click Database Map in the left sidebar.

## Finding a table and its links

Open the Tables & Connections tab to search for a table.
Type a table name or column name in the search box.
You can switch between three views in the top right corner.

- Split List puts the table list on the left and details on the right.
- Card Grid shows tables as cards with linked tables and programs.
- Full Map opens a wider diagram with connected tables and programs.

Click any table chip or diagram box to jump to that table.
Click any program chip under Used By Programs to open that program.
Use the Back button or the trail pills to retrace your steps.

Each table has five detail tabs.

- Map draws the table in the center with incoming and outgoing links.
- Columns lists each field, data type, primary key, and linked column.
- Connections lists each link and the programs that use it.
- Indexes & Keys compares uniPaaS definitions with SQL Server indexes.
- Where Used lists every program that reads or writes the table.

## Finding a program and its links

Open the Programs tab to browse active MyFlo programs.
Search by program name, program ID, folder, or table name.
Use the quick filter pills to narrow down the list.

- Uses Tables keeps programs that touch at least one table.
- Links Programs keeps programs connected to another program.
- Writes to DB keeps programs that save or change table data.

The Programs tab has Split List, Card Grid, and Full Map views too.
Click any program to open its four detail tabs.

- Map shows callers on the left and linked items on the right.
- Tables Touched shows if the program reads or writes each table.
- Program Calls lists programs it calls and programs that call it.
- Column Links shows the column joins used inside that program.

Click any table badge to jump back to Tables & Connections.
Click any program badge to keep following the chain.
Trail pills mark tables with T and programs with P.

## Reading the colors

Colors mean the same thing on maps, cards, and chips.

- Green marks a read-only table link or the item you are viewing.
- Amber marks a table where a program writes or updates data.
- Blue marks incoming items, such as programs calling this one.
- Purple marks outgoing program calls from the current program.

## Two ways to update the map

Click Folders & Import in the top right corner of Database Map.
Both update options appear side by side in the panel.

### Way 1: Scan a saved folder

Use this when the server can reach the MyFlo XML folder directly.

1. Click Add Folder inside the Update Database Map panel.
2. Enter a short name, such as MyFlo Source XML.
3. Paste the folder path, or click Browse to pick it.
4. Check for the green DataSources.xml label to confirm the folder.
5. Keep Skip NU / BU / Backup checked to ignore old backup copies.
6. Keep SQL Server sync checked to load live SQL indexes and keys.
7. Check Set as default to attach this folder to Scan Now.
8. Click Add Folder to save it.

Once a folder is saved, updating takes one click.
Click Scan Now in the top header whenever the source files change.
If a folder uses a SQL Server login, a small box asks for the password.
The app never stores that password.

### Way 2: Import a JSON snapshot

Use this on cloud hosting or when sharing a scan from another PC.

1. On the PC with the latest scan, click Export Current JSON.
2. Send the downloaded myflo-schema-map.json file to your teammate.
3. On the target site, open Folders & Import.
4. Drop the JSON file in the upload box, or click to pick it.

The map updates right away and replaces the previous snapshot.

## Quick answers

Can I see unused or backup programs?
Edit the saved folder and uncheck Skip NU / BU / Backup before scanning.

Do I need to add the folder again next time?
No.
Saved folders stay listed until you edit or remove them.

Can I paste a diagram into a document or chat?
Yes.
Open any Map view and click Copy Mermaid or Copy Mermaid ER.

Who can run scans or import files?
Only staff with the Database Map scan permission can run updates.
Other staff with menu access can still search and read the map.
