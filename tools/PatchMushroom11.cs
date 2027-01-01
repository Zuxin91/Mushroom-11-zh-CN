using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using dnlib.DotNet;
using dnlib.DotNet.Emit;

// Injects the Simplified Chinese language option into Mushroom 11's
// CMushroomManager without touching the large scene files.
//
// 1. Awake(): replace the serialized one-entry language arrays with
//    {"ENGLISH", "简体中文"} / {"en", "fr"}; the French locale slot is
//    repurposed for the community Chinese localization.
// 2. languageCodeFromSteam(): map Steam's schinese/tchinese to "fr" so
//    Chinese clients select the translated locale on first launch.
internal static class PatchMushroom11
{
    private static Instruction Load(OpCode op)
    {
        return Instruction.Create(op);
    }

    private static Instruction Load(OpCode op, string operand)
    {
        return Instruction.Create(op, operand);
    }

    private static Instruction Load(OpCode op, IField operand)
    {
        return Instruction.Create(op, operand);
    }

    private static Instruction Load(OpCode op, ITypeDefOrRef operand)
    {
        return Instruction.Create(op, operand);
    }

    private static Instruction Load(OpCode op, IMethod operand)
    {
        return Instruction.Create(op, operand);
    }

    private static Instruction Load(OpCode op, Instruction operand)
    {
        return Instruction.Create(op, operand);
    }

    private static void InsertAfter(MethodDef method, Instruction anchor, IList<Instruction> instructions)
    {
        int index = method.Body.Instructions.IndexOf(anchor);
        for (int i = 0; i < instructions.Count; i++)
            method.Body.Instructions.Insert(index + 1 + i, instructions[i]);
    }

    public static int Main(string[] args)
    {
        if (args.Length != 2)
        {
            Console.Error.WriteLine("Usage: PatchMushroom11 <input Assembly-CSharp.dll> <output Assembly-CSharp.dll>");
            return 2;
        }

        string input = Path.GetFullPath(args[0]);
        string output = Path.GetFullPath(args[1]);
        if (String.Equals(input, output, StringComparison.OrdinalIgnoreCase))
        {
            Console.Error.WriteLine("Input and output must be different files.");
            return 2;
        }

        using (ModuleDefMD module = ModuleDefMD.Load(input))
        {
            TypeDef manager = module.Find("CMushroomManager", false);
            if (manager == null)
            {
                Console.Error.WriteLine("CMushroomManager type was not found.");
                return 3;
            }

            FieldDef languages = manager.FindField("m_languages");
            FieldDef codes = manager.FindField("m_languageCodes");
            MethodDef awake = manager.FindMethod("Awake");
            MethodDef steamLanguage = manager.FindMethod("languageCodeFromSteam");
            if (languages == null || codes == null || awake == null || steamLanguage == null ||
                awake.Body == null || steamLanguage.Body == null)
            {
                Console.Error.WriteLine("Expected fields/methods were not found in CMushroomManager.");
                return 3;
            }

            ITypeDefOrRef stringType = module.CorLibTypes.String.TypeDefOrRef;

            // --- Awake: install the two language choices after `g = this`. ---
            Instruction anchor = awake.Body.Instructions.FirstOrDefault(
                i => i.OpCode == OpCodes.Stsfld && i.Operand is IField && ((IField)i.Operand).Name == "g");
            if (anchor == null)
            {
                Console.Error.WriteLine("Could not locate the `g = this` store in Awake().");
                return 4;
            }

            var install = new List<Instruction>
            {
                Load(OpCodes.Ldarg_0),
                Load(OpCodes.Ldc_I4_2),
                Load(OpCodes.Newarr, stringType),
                Load(OpCodes.Dup),
                Load(OpCodes.Ldc_I4_0),
                Load(OpCodes.Ldstr, "ENGLISH"),
                Load(OpCodes.Stelem_Ref),
                Load(OpCodes.Dup),
                Load(OpCodes.Ldc_I4_1),
                Load(OpCodes.Ldstr, "\u7B80\u4F53\u4E2D\u6587"),
                Load(OpCodes.Stelem_Ref),
                Load(OpCodes.Stfld, languages),
                Load(OpCodes.Ldarg_0),
                Load(OpCodes.Ldc_I4_2),
                Load(OpCodes.Newarr, stringType),
                Load(OpCodes.Dup),
                Load(OpCodes.Ldc_I4_0),
                Load(OpCodes.Ldstr, "en"),
                Load(OpCodes.Stelem_Ref),
                Load(OpCodes.Dup),
                Load(OpCodes.Ldc_I4_1),
                Load(OpCodes.Ldstr, "fr"),
                Load(OpCodes.Stelem_Ref),
                Load(OpCodes.Stfld, codes),
            };
            InsertAfter(awake, anchor, install);

            // Chinese is the out-of-the-box default; an existing preference (for
            // example LANG=en after switching to English) still takes priority.
            Instruction langPref = awake.Body.Instructions.FirstOrDefault(
                i => i.OpCode == OpCodes.Ldstr && i.Operand is string && (string)i.Operand == "LANG");
            if (langPref == null)
            {
                Console.Error.WriteLine("Could not locate the LANG preference lookup in Awake().");
                return 4;
            }
            var defaultChinese = new List<Instruction>
            {
                Load(OpCodes.Ldarg_0),
                Load(OpCodes.Ldstr, "fr"),
                Load(OpCodes.Stfld, manager.FindField("m_defaultLang")),
            };
            int langPrefIndex = awake.Body.Instructions.IndexOf(langPref);
            for (int i = 0; i < defaultChinese.Count; i++)
                awake.Body.Instructions.Insert(langPrefIndex + i, defaultChinese[i]);

            // --- languageCodeFromSteam: route both Chinese Steam locales to the Chinese slot. ---
            var steamIl = steamLanguage.Body.Instructions;
            Instruction originalFirst = steamIl[0];
            MethodDef setLanguage = manager.FindMethod("setLanguage");
            IMethod stringEquals = (setLanguage != null && setLanguage.Body != null ? setLanguage.Body.Instructions : steamIl)
                .Where(i => i.OpCode == OpCodes.Call && i.Operand is IMethod && ((IMethod)i.Operand).Name == "op_Equality")
                .Select(i => (IMethod)i.Operand)
                .FirstOrDefault(m => m.DeclaringType != null && m.DeclaringType.FullName == "System.String");
            if (stringEquals == null)
            {
                Console.Error.WriteLine("Could not locate System.String.op_Equality in languageCodeFromSteam().");
                return 4;
            }

            Instruction useChinese = Load(OpCodes.Ldstr, "fr");
            Instruction returnChinese = Load(OpCodes.Ret);
            var prefix = new List<Instruction>
            {
                Load(OpCodes.Ldarg_1),
                Load(OpCodes.Ldstr, "schinese"),
                Load(OpCodes.Call, stringEquals),
                Load(OpCodes.Brtrue, useChinese),
                Load(OpCodes.Ldarg_1),
                Load(OpCodes.Ldstr, "tchinese"),
                Load(OpCodes.Call, stringEquals),
                Load(OpCodes.Brfalse, originalFirst),
                useChinese,
                returnChinese,
            };
            // InsertBefore the original first instruction in forward order, preserving block order.
            int originalIndex = steamIl.IndexOf(originalFirst);
            for (int i = 0; i < prefix.Count; i++)
                steamIl.Insert(originalIndex + i, prefix[i]);

            module.Write(output);
            Console.WriteLine("Patched: " + output);
            return 0;
        }
    }
}
