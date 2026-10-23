import sys
from OCP.STEPCAFControl import STEPCAFControl_Reader
from OCP.TDocStd import TDocStd_Document
from OCP.TCollection import TCollection_ExtendedString
from OCP.XCAFDoc import XCAFDoc_DocumentTool
from OCP.TDF import TDF_LabelSequence
from OCP.TDataStd import TDataStd_Name
doc = TDocStd_Document(TCollection_ExtendedString("XmlOcaf"))
r = STEPCAFControl_Reader(); r.SetNameMode(True)
r.ReadFile(sys.argv[1]); r.Transfer(doc)
st = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
fr = TDF_LabelSequence(); st.GetFreeShapes(fr)
print("free shapes", fr.Length())
def nm(l):
    a = TDataStd_Name()
    return a.GetID() and (l.FindAttribute(TDataStd_Name.GetID_s(), a) and a.Get().ToExtString())
names=[]
def walk(l,d=0):
    names.append((d,nm(l)))
    c = TDF_LabelSequence(); st.GetComponents_s(l,c)
    for i in range(1,c.Length()+1): walk(c.Value(i),d+1)
for i in range(1,fr.Length()+1): walk(fr.Value(i))
print(len(names)); print(names[:12]); print(sum(1 for d,n in names if n is None), "unnamed")
