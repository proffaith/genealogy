# How to use Faith Family Chart Maker

This program reads a chapter from your Word memoir and makes a pedigree chart
of any person in that chapter. The chart is saved as a PNG picture that you
can insert into a Word document.

## Before the first time you use it

A one-time setup step — Tim will have done this for you, but if you ever need
to do it yourself:

1. Open the program.
2. Click **Settings…** in the top right.
3. Paste in your Anthropic API key.
4. Click **Save**.

That's it. You will never see this screen again unless your key changes.

## Making a chart — the four steps

### 1. Choose a Word document

Click **Browse for .docx…** and pick the Word document with your memoir.

> **Note:** The program needs the modern `.docx` format. If your file ends in
> the older `.doc`, open it in Word and use **File → Save As**, then choose
> **Word Document (.docx)** from the format menu. Save it next to the original.
> You only have to do this once per memoir part.

### 2. Pick a chapter

A dropdown appears with the chapter headings the program found. Click the
chapter you want a chart from.

Click **Read this chapter**. The program will think for 10 to 30 seconds.

### 3. Review the people

A list appears showing every person the program found in that chapter, with
their birth and death years if known.

Read through it. If anything looks badly wrong (e.g., a person is missing or
has the wrong year), you have two choices:

- **For small mistakes**, just pick a different person as the subject in the
  next step — the chart will still come out right for that person's line.
- **For big mistakes**, close the program and edit the Word document to make
  the prose clearer, then try again. The most reliable prose pattern is:

> "John Smith was born in 1840 in Pittsburgh, Pa., and died in 1910 in
> Cleveland, Ohio. He married Mary JONES in 1862.
> 1. James Smith (1863-1940) ..."

The program is good at understanding prose like this — full names, dates,
places, "married" or "remarried," and numbered lists of children.

### 4. Make the chart

- **Chart subject** — pick the person at the centre of the chart. The chart
  will show their direct ancestors fanning out to the right.
- **Generations** — pick **4** for a slightly smaller, more readable chart, or
  **5** for one extra generation of ancestors (twice as many boxes on the right
  edge).

Click **Generate chart**. The chart appears on screen and is saved as a PNG
picture in the same folder as your Word document, with a name like
`Pedigree_AndrewDavisFaith_5gen.png`.

## Putting the chart into your Word document

1. Open the Word document where you want the chart.
2. Click where you want the chart to go.
3. Use the **Insert → Pictures → This Device…** menu in Word.
4. Pick the PNG file the program just made. (It's in the same folder as your
   memoir.)
5. The chart appears. Drag the corners to resize it if needed.

## Tips

- A 5-generation chart is wide. If you're putting it in Word, use landscape
  orientation for that page, or make the chart smaller.
- The program also saves a PDF version of the chart with the same name. That's
  for printing — it stays crisp at any size.
- Empty boxes on the chart aren't mistakes. They mean the chapter didn't
  document that ancestor. Each empty box is a research opportunity.
- You can run the program over and over to make charts for different people
  from the same chapter — pick a new subject in step 4 and click Generate again.

## If something goes wrong

- **"The chapter could not be read"** — your internet might be off, or the API
  key might be wrong. Check Settings.
- **"Could not read the document"** — the file might still be open in Word.
  Close it in Word and try again.
- **Windows says "Windows protected your PC"** the first time you open the
  program — click **More info**, then **Run anyway**. It only warns once.

If anything else looks broken, take a screenshot and send it to Tim.
