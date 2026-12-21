#:property PublishAot=false
// .NET 10 file-based app. Only read metadata. No assembly loading or execution.
using System.Reflection.Metadata;
using System.Reflection.PortableExecutable;
using System.Text.RegularExpressions;

using var pe = new PEReader(File.OpenRead(args[0]));
var metadata = pe.GetMetadataReader();
var events = new HashSet<string> {
    "Click", "LinkClick", "CellClick", "SelectedIndexChanged", "CheckedChanged",
    "ValueChanged", "TextChanged", "SelectionChangeCommitted", "MouseUp", "MouseDown",
    "MouseMove", "MouseLeave", "KeyPress", "Selected", "Selecting", "SelectionChanged",
    "DropDownClosed", "LostFocus", "Validating", "Validated", "FormClosing"
};
var rows = new SortedSet<string>(StringComparer.Ordinal);
foreach (var handle in metadata.MethodDefinitions) {
    var method = metadata.GetMethodDefinition(handle);
    var name = metadata.GetString(method.Name);
    int pos = name.LastIndexOf('_');
    if (pos < 1 || !events.Contains(name[(pos + 1)..])) continue;
    var owner = metadata.GetString(metadata.GetTypeDefinition(method.GetDeclaringType()).Name);
    if (!Regex.IsMatch(owner + name, @"^[a-zA-Z0-9_]+$"))
        throw new InvalidDataException("Inspect unexpected metadata name before exporting");
    rows.Add($"{owner},{name[..pos]},{name[(pos + 1)..]}");
}
using var output = new StreamWriter(new FileStream(args[1], FileMode.CreateNew));
output.NewLine = "\n";
output.WriteLine("owner,candidate,event");
foreach (var row in rows) output.WriteLine(row);

// Index typed WinForms and ComponentOne fields, including controls with shared handlers.
if (args.Length < 3) return;
var groups = new SortedDictionary<string, SortedSet<string>>(StringComparer.Ordinal);
foreach (var handle in metadata.FieldDefinitions) {
    var field = metadata.GetFieldDefinition(handle);
    var signature = metadata.GetBlobReader(field.Signature);
    if (signature.ReadSignatureHeader().Kind != SignatureKind.Field ||
        signature.ReadSignatureTypeCode() != SignatureTypeCode.TypeHandle) continue;
    var type = signature.ReadTypeHandle();
    if (type.Kind != HandleKind.TypeReference) continue;
    var reference = metadata.GetTypeReference((TypeReferenceHandle)type);
    var ns = metadata.GetString(reference.Namespace);
    if (ns != "System.Windows.Forms" && !ns.StartsWith("C1.", StringComparison.Ordinal)) continue;
    var widget = metadata.GetString(reference.Name);
    var owner = metadata.GetString(metadata.GetTypeDefinition(field.GetDeclaringType()).Name);
    var fieldName = metadata.GetString(field.Name);
    if (!Regex.IsMatch(owner + widget + fieldName, @"^[a-zA-Z0-9_]+$"))
        throw new InvalidDataException("Check unexpected field name before exporting");
    var key = $"{owner},{ns}.{widget}";
    if (!groups.ContainsKey(key)) groups.Add(key, new SortedSet<string>(StringComparer.Ordinal));
    groups[key].Add(fieldName);
}
using var fields = new StreamWriter(new FileStream(args[2], FileMode.CreateNew));
fields.NewLine = "\n";
fields.WriteLine("owner,type,count,fields");
foreach (var (key,names) in groups)
    fields.WriteLine($"{key},{names.Count},{string.Join(" ",names)}");
